# -*- coding: utf-8 -*-
import base64
import io
import json
import logging

import openpyxl
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

LTS_QUOTE_AI_API_KEY_PARAM = 'lts_quote_ai.anthropic_api_key'
LTS_QUOTE_AI_MODEL = 'claude-opus-5-5'
LTS_QUOTE_AI_MAX_BYTES = 25 * 1024 * 1024  # the API accepts at most 32 MB per request, base64 adds a third
LTS_QUOTE_AI_UNASSIGNED = 'Unassigned'

PDF_MIMETYPES = {'application/pdf'}
IMAGE_MIMETYPES = {'image/png', 'image/jpeg', 'image/gif', 'image/webp'}
EXCEL_MIMETYPES = {'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
TEXT_MIMETYPES = {'text/csv', 'text/plain'}
SUPPORTED_MIMETYPES = PDF_MIMETYPES | IMAGE_MIMETYPES | EXCEL_MIMETYPES | TEXT_MIMETYPES

DEFAULT_STRUCTURE = """Base vehicle
- Chassis
- Vehicle options
Refrigerated body
- Insulated box
- Doors and interior
Refrigeration
- Refrigeration unit
- Installation
Delivery and services"""

SYSTEM_PROMPT = """You prepare draft customer quotations for a company that builds refrigerated vans.
You receive supplier offers (PDF, spreadsheet text or images) and the quotation structure: a list of
sections, each with optional subsections.

Rules:
- Return one line per offered item. Do not invent items, quantities or prices.
- Put every line into exactly one section and, if that section has subsections, exactly one subsection.
  Copy section and subsection names exactly as given. Use an empty subsection for sections without
  subsections.
- If an item fits nowhere, use the section "Unassigned" and an empty subsection.
- unit_cost is the net price per unit the supplier charges, after line discounts, without VAT.
  If a supplier gives a global discount, spread it over that supplier's lines and say so in notes.
- Skip subtotals, totals and VAT lines. Keep freight, packaging or installation as their own lines.
- currency is the ISO code of the supplier's price (e.g. CHF, EUR).
- source names the file and the page or sheet, e.g. "offer.pdf, p. 2".
- Write descriptions in the language of the offer, short and clear for the end customer. The end customer
  sees them: never mention supplier names, purchase prices, discounts, offer numbers or file names there.
- Use notes for anything the salesperson must check: assumptions, unreadable values, alternatives,
  validity dates, different currencies. Leave notes empty if there is nothing to check."""

RESPONSE_SCHEMA = {
    'type': 'object',
    'properties': {
        'lines': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'section': {'type': 'string'},
                    'subsection': {'type': 'string'},
                    'description': {'type': 'string'},
                    'quantity': {'type': 'number'},
                    'unit_cost': {'type': 'number'},
                    'currency': {'type': 'string'},
                    'supplier': {'type': 'string'},
                    'source': {'type': 'string'},
                },
                'required': ['section', 'subsection', 'description', 'quantity', 'unit_cost', 'currency',
                             'supplier', 'source'],
                'additionalProperties': False,
            },
        },
        'notes': {'type': 'string'},
    },
    'required': ['lines', 'notes'],
    'additionalProperties': False,
}


class LtsQuoteAiWizard(models.TransientModel):
    _name = 'lts.quote.ai.wizard'
    _description = 'Draft quotation lines from supplier offers'

    lts_order_id = fields.Many2one(
        'sale.order', string='Quotation', required=True, ondelete='cascade',
        help='Quotation that receives the draft lines.')
    lts_attachment_ids = fields.Many2many(
        'ir.attachment', 'lts_quote_ai_wizard_attachment_rel', 'wizard_id', 'attachment_id',
        string='Supplier Offers',
        help='Files attached to the quotation that Claude reads: PDF, Excel (.xlsx), CSV, text or images.')
    lts_structure = fields.Text(
        string='Structure', required=True, default=DEFAULT_STRUCTURE,
        help='One section per line. Lines starting with "-" are subsections of the section above.')
    lts_markup_percent = fields.Float(
        string='Markup (%)', default=0.0,
        help='Added to the supplier cost to get the sales price of each line.')

    # Actions

    def action_generate(self):
        """Send the offers to Claude and add the returned lines to the quotation."""
        self.ensure_one()
        order = self.lts_order_id
        if order.state not in ('draft', 'sent'):
            raise UserError(self.env._("Draft lines can only be added to quotations."))
        if not self.lts_attachment_ids:
            raise UserError(self.env._("Select at least one supplier offer."))
        structure = self._lts_parse_structure(self.lts_structure)
        if not structure:
            raise UserError(self.env._("Enter at least one section in the structure."))
        content = self._lts_build_content(structure)
        result = self._lts_call_claude(content)
        ai_lines = result.get('lines') or []
        if not ai_lines:
            raise UserError(self.env._("Claude found no offered items in the selected files."))
        lines = self._lts_create_lines(structure, ai_lines)
        foreign_currencies = sorted({
            (line.get('currency') or '').strip().upper() for line in ai_lines
        } - {'', order.currency_id.name})
        self._lts_post_summary(lines, result.get('notes') or '', foreign_currencies)
        return {'type': 'ir.actions.act_window_close'}

    # Helpers

    @api.model
    def _lts_is_supported(self, attachment):
        return attachment.mimetype in SUPPORTED_MIMETYPES

    @api.model
    def _lts_parse_structure(self, text):
        """Return [(section, [subsection, ...]), ...] in the order given."""
        structure = []
        for raw_line in (text or '').splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith('-'):
                name = line.lstrip('-').strip()
                if name and structure:
                    structure[-1][1].append(name)
                elif name:
                    structure.append((name, []))
            else:
                structure.append((line, []))
        return structure

    def _lts_build_content(self, structure):
        """Message content for Claude: one block per file, then the structure."""
        attachments = self.lts_attachment_ids
        unsupported = attachments.filtered(lambda a: not self._lts_is_supported(a))
        if unsupported:
            raise UserError(self.env._(
                "These files cannot be read: %(files)s. Use PDF, Excel (.xlsx), CSV, text or images.",
                files=', '.join(unsupported.mapped('name'))))
        if sum(attachments.mapped('file_size')) > LTS_QUOTE_AI_MAX_BYTES:
            raise UserError(self.env._("The selected files are too large together (max. 25 MB)."))

        content = []
        for attachment in attachments:
            raw = attachment.raw or b''
            content.append({'type': 'text', 'text': 'File: %s' % attachment.name})
            if attachment.mimetype in PDF_MIMETYPES:
                content.append({
                    'type': 'document',
                    'title': attachment.name,
                    'source': {'type': 'base64', 'media_type': 'application/pdf',
                               'data': base64.standard_b64encode(raw).decode()},
                })
            elif attachment.mimetype in IMAGE_MIMETYPES:
                content.append({
                    'type': 'image',
                    'source': {'type': 'base64', 'media_type': attachment.mimetype,
                               'data': base64.standard_b64encode(raw).decode()},
                })
            elif attachment.mimetype in EXCEL_MIMETYPES:
                content.append({'type': 'text', 'text': self._lts_excel_to_text(raw)})
            else:
                content.append({'type': 'text', 'text': raw.decode('utf-8', errors='replace')})

        structure_text = '\n'.join(
            section + ''.join('\n  - %s' % sub for sub in subsections)
            for section, subsections in structure)
        content.append({
            'type': 'text',
            'text': 'Quotation structure:\n%s\n\nExtract the offered items into this structure.' % structure_text,
        })
        return content

    @api.model
    def _lts_excel_to_text(self, raw):
        """Spreadsheet as tab-separated text, one block per sheet (formulas as their last saved values)."""
        try:
            workbook = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        except Exception as error:  # openpyxl raises several unrelated types for broken files
            raise UserError(self.env._("The Excel file cannot be read: %s", error)) from error
        parts = []
        for sheet in workbook.worksheets:
            rows = []
            for row in sheet.iter_rows(values_only=True):
                cells = ['' if value is None else str(value) for value in row]
                if any(cells):
                    rows.append('\t'.join(cells).rstrip('\t'))
            if rows:
                parts.append('Sheet: %s\n%s' % (sheet.title, '\n'.join(rows)))
        workbook.close()
        return '\n\n'.join(parts) or '(empty spreadsheet)'

    def _lts_call_claude(self, content):
        """Ask Claude for the lines; returns the parsed JSON ({'lines': [...], 'notes': '...'})."""
        # sudo: the API key is a system parameter that salespeople may not read themselves
        api_key = (self.env['ir.config_parameter'].sudo().get_str(LTS_QUOTE_AI_API_KEY_PARAM) or '').strip()
        if not api_key:
            raise UserError(self.env._(
                "No Anthropic API key is set. An administrator adds it under Settings > Technical > "
                "System Parameters with the key %s.", LTS_QUOTE_AI_API_KEY_PARAM))
        try:
            import anthropic
        except ImportError as error:
            raise UserError(self.env._(
                "The Python package 'anthropic' is not installed (see requirements.txt).")) from error

        client = anthropic.Anthropic(api_key=api_key, timeout=300.0)
        try:
            response = client.beta.messages.create(
                model=LTS_QUOTE_AI_MODEL,
                max_tokens=16000,
                # on a safety decline the API retries the request on a fallback model
                betas=['server-side-fallback-2026-07-01'],
                fallbacks='default',
                system=SYSTEM_PROMPT,
                messages=[{'role': 'user', 'content': content}],
                output_config={
                    'effort': 'medium',
                    'format': {'type': 'json_schema', 'schema': RESPONSE_SCHEMA},
                },
            )
        except anthropic.AuthenticationError as error:
            raise UserError(self.env._("The Anthropic API key was rejected. Check the system parameter.")) from error
        except anthropic.RateLimitError as error:
            raise UserError(self.env._("Claude is busy right now. Try again in a minute.")) from error
        except anthropic.APIStatusError as error:
            _logger.warning("Claude request failed (%s, request %s): %s",
                            error.status_code, error.request_id, error.message)
            raise UserError(self.env._("Claude returned an error: %s", error.message)) from error
        except anthropic.APIConnectionError as error:
            _logger.warning("Claude not reachable: %s", error)
            raise UserError(self.env._("Claude cannot be reached. Check the internet connection.")) from error

        _logger.info("Claude quote draft for %s: request %s, stop %s, %s input / %s output tokens",
                     self.lts_order_id.name, response._request_id, response.stop_reason,
                     response.usage.input_tokens, response.usage.output_tokens)
        if response.stop_reason == 'refusal':
            raise UserError(self.env._("Claude declined to process these files."))
        if response.stop_reason == 'max_tokens':
            raise UserError(self.env._("The offers are too long for one run. Select fewer files."))
        text = next((block.text for block in response.content if block.type == 'text'), '')
        try:
            return json.loads(text)
        except ValueError as error:
            raise UserError(self.env._("Claude returned an unexpected answer. Try again.")) from error

    def _lts_create_lines(self, structure, ai_lines):
        """Create section, subsection and item lines in the order of the structure."""
        order = self.lts_order_id
        known = {section: set(subsections) for section, subsections in structure}
        grouped = {}
        for ai_line in ai_lines:
            section = (ai_line.get('section') or '').strip()
            subsection = (ai_line.get('subsection') or '').strip()
            if section not in known:
                section, subsection = LTS_QUOTE_AI_UNASSIGNED, ''
            elif subsection not in known[section]:
                subsection = ''
            grouped.setdefault((section, subsection), []).append(ai_line)

        ordered = list(structure) + [(LTS_QUOTE_AI_UNASSIGNED, [])]
        sequence = max(order.order_line.mapped('sequence') or [0])
        uom_unit = self.env.ref('uom.product_uom_unit')
        factor = 1 + (self.lts_markup_percent or 0.0) / 100
        vals_list = []
        for section, subsections in ordered:
            if not any(key[0] == section for key in grouped):
                continue
            sequence += 1
            vals_list.append({'order_id': order.id, 'display_type': 'line_section', 'name': section,
                              'sequence': sequence})
            for subsection in [''] + subsections:
                items = grouped.get((section, subsection))
                if not items:
                    continue
                if subsection:
                    sequence += 1
                    vals_list.append({'order_id': order.id, 'display_type': 'line_subsection',
                                      'name': subsection, 'sequence': sequence})
                for item in items:
                    sequence += 1
                    vals_list.append(self._lts_item_vals(item, sequence, uom_unit, factor))
        return self.env['sale.order.line'].create(vals_list)

    def _lts_item_vals(self, item, sequence, uom_unit, factor):
        unit_cost = float(item.get('unit_cost') or 0.0)
        cost_info = ' · '.join(filter(None, [
            item.get('supplier'), item.get('source'),
            'cost %.2f %s' % (unit_cost, item.get('currency') or ''),
        ]))
        return {
            'order_id': self.lts_order_id.id,
            'sequence': sequence,
            'name': (item.get('description') or '').strip(),
            'lts_quote_ai_supplier_info': cost_info.strip(),
            'product_uom_qty': float(item.get('quantity') or 0.0),
            'product_uom_id': uom_unit.id,
            'price_unit': self.lts_order_id.currency_id.round(unit_cost * factor),
        }

    def _lts_post_summary(self, lines, notes, foreign_currencies):
        order = self.lts_order_id
        items = lines.filtered(lambda line: not line.display_type)
        body = Markup('<p><b>%s</b></p><p>%s</p>') % (
            self.env._("Draft lines created by Claude (AI). Check every line before sending."),
            self.env._("%(count)s lines from: %(files)s. Markup: %(markup)s %%.",
                       count=len(items), files=', '.join(self.lts_attachment_ids.mapped('name')),
                       markup=self.lts_markup_percent),
        )
        if notes.strip():
            body += Markup('<p><b>%s</b><br/>%s</p>') % (
                self.env._("Notes from Claude:"), Markup('<br/>').join(notes.strip().splitlines()))
        if foreign_currencies:
            body += Markup('<p>%s</p>') % self.env._(
                "Some supplier prices are in %(currencies)s, not in %(currency)s. They were not converted.",
                currencies=', '.join(foreign_currencies), currency=order.currency_id.name)
        order.message_post(body=body)
