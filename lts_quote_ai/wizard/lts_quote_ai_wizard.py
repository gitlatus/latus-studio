# -*- coding: utf-8 -*-
import base64
import hashlib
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
LTS_QUOTE_AI_MAX_PRODUCTS = 300
LTS_QUOTE_AI_UNASSIGNED = 'Unassigned'

PDF_MIMETYPES = {'application/pdf'}
IMAGE_MIMETYPES = {'image/png', 'image/jpeg', 'image/gif', 'image/webp'}
EXCEL_MIMETYPES = {'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
TEXT_MIMETYPES = {'text/csv', 'text/plain'}
SUPPORTED_MIMETYPES = PDF_MIMETYPES | IMAGE_MIMETYPES | EXCEL_MIMETYPES | TEXT_MIMETYPES

SYSTEM_PROMPT = """You prepare draft customer quotations in Odoo for a company that builds refrigerated vans.

You work in one of two modes:
- conversation: you receive the written summary of a sales conversation. Propose the positions the customer
  needs, grouped by component. Leave prices and technical details you do not know open.
- offers: you receive the current draft quotation (lines with their line_id) and one or more supplier offers
  (PDF, spreadsheet text, text or images). Use the offers to complete existing lines (action "update" with
  their line_id) and propose new lines for offered items the draft lacks (action "add", line_id 0).
  Never add a line for an item that an existing line already represents: update that line instead.

General rules:
- component must be one of the component names given, copied exactly. Use "Unassigned" if none fits.
- product_id: the id of a catalog product only if it clearly matches the item (type and size). Otherwise 0.
  Never guess a product.
- quantity: the quantity needed. Use 1 if the source gives none.
- unit_cost: the supplier's net price per unit after discounts, without VAT. 0 if unknown (conversation).
  If a supplier gives a global discount, spread it over that supplier's lines and say so in notes.
- currency: ISO code of unit_cost (e.g. CHF, EUR), empty if unit_cost is 0.
- sales_price: 0, unless one of the company rules below defines a price rule for this item. With a
  product_id, always 0: Odoo uses the product's price.
- supplier and source: supplier name and file with page or sheet (offers); empty in conversation mode.
- description: customer-facing, in the language of the source, short and clear. Never mention supplier
  names, purchase prices, discounts, offer numbers or file names there. With a product_id, describe only
  what differs from the product, or leave it empty.
- needs_review: true if anything is uncertain (assignment, variant, quantity, price) or technical details
  are missing; review_reason says briefly what to check. Otherwise false and empty. On "update",
  review_reason replaces the line's current review note: repeat only what is still open.
- Skip subtotals, totals and VAT lines. Freight, transfer or installation are their own lines.
- notes: what the salesperson must know: open questions, assumptions, options not taken over, validity,
  delivery times, currencies. Empty if nothing.

The company maintains the components, rules and examples below. Follow them; they win over the general
rules where they differ."""

RESPONSE_SCHEMA = {
    'type': 'object',
    'properties': {
        'positions': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'action': {'type': 'string', 'enum': ['update', 'add']},
                    'line_id': {'type': 'integer'},
                    'component': {'type': 'string'},
                    'description': {'type': 'string'},
                    'product_id': {'type': 'integer'},
                    'quantity': {'type': 'number'},
                    'unit_cost': {'type': 'number'},
                    'currency': {'type': 'string'},
                    'sales_price': {'type': 'number'},
                    'supplier': {'type': 'string'},
                    'source': {'type': 'string'},
                    'needs_review': {'type': 'boolean'},
                    'review_reason': {'type': 'string'},
                },
                'required': ['action', 'line_id', 'component', 'description', 'product_id', 'quantity',
                             'unit_cost', 'currency', 'sales_price', 'supplier', 'source', 'needs_review',
                             'review_reason'],
                'additionalProperties': False,
            },
        },
        'notes': {'type': 'string'},
    },
    'required': ['positions', 'notes'],
    'additionalProperties': False,
}


class LtsQuoteAiWizard(models.TransientModel):
    _name = 'lts.quote.ai.wizard'
    _description = 'Draft or complete a quotation with Claude'

    lts_mode = fields.Selection(
        selection=[('conversation', 'From conversation summary'), ('offers', 'Add supplier offers')],
        string='Mode', required=True, default='offers',
        help='Conversation summary: create a new draft quotation. Supplier offers: complete an existing draft.')
    lts_partner_id = fields.Many2one(
        'res.partner', string='Customer', help='Customer of the new draft quotation.')
    lts_conversation = fields.Text(
        string='Conversation Summary',
        help='Written summary of the customer conversation, e.g. pasted from a meeting assistant.')
    lts_order_id = fields.Many2one(
        'sale.order', string='Quotation', ondelete='cascade',
        help='Draft quotation the supplier offers are added to.')
    lts_attachment_ids = fields.Many2many(
        'ir.attachment', 'lts_quote_ai_wizard_attachment_rel', 'wizard_id', 'attachment_id',
        string='Supplier Offers',
        help='Files attached to the quotation that Claude reads: PDF, Excel (.xlsx), CSV, text or images. '
             'Files already processed for this quotation are skipped.')

    # Actions

    def action_generate(self):
        """Create (conversation) or complete (offers) the draft quotation with Claude's answer."""
        self.ensure_one()
        if self.lts_mode == 'conversation':
            return self._lts_run_conversation()
        return self._lts_run_offers()

    # Helpers: the two flows

    def _lts_run_conversation(self):
        text = (self.lts_conversation or '').strip()
        if not self.lts_partner_id:
            raise UserError(self.env._("Select the customer."))
        if not text:
            raise UserError(self.env._("Paste the conversation summary."))
        order = self.env['sale.order'].create({'partner_id': self.lts_partner_id.id})
        self.lts_order_id = order
        content = [{'type': 'text', 'text': 'Conversation summary:\n%s' % text}]
        sources = [{'name': self.env._("Conversation summary"), 'lts_kind': 'conversation',
                    'lts_checksum': hashlib.sha1(text.encode()).hexdigest()}]
        self._lts_process('conversation', content, sources, skipped=[])
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'res_id': order.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def _lts_run_offers(self):
        order = self.lts_order_id
        if not order:
            raise UserError(self.env._("Select the quotation."))
        if order.state not in ('draft', 'sent'):
            raise UserError(self.env._("Supplier offers can only be added to quotations."))
        if not self.lts_attachment_ids:
            raise UserError(self.env._("Select at least one supplier offer."))
        processed = set(order.lts_quote_ai_source_ids.mapped('lts_checksum'))
        seen = set()
        new_attachments = self.env['ir.attachment']
        skipped = []
        for attachment in self.lts_attachment_ids:
            if attachment.checksum in processed or attachment.checksum in seen:
                skipped.append(attachment.name)
            else:
                seen.add(attachment.checksum)
                new_attachments |= attachment
        if not new_attachments:
            raise UserError(self.env._(
                "These files were already processed for this quotation: %s. No lines were changed.",
                ', '.join(skipped)))
        content = self._lts_offer_blocks(new_attachments)
        sources = [{'name': a.name, 'lts_kind': 'offer', 'lts_checksum': a.checksum} for a in new_attachments]
        self._lts_process('offers', content, sources, skipped)
        return {'type': 'ir.actions.act_window_close'}

    def _lts_process(self, mode, document_blocks, sources, skipped):
        """Ask Claude, apply the positions to the draft, record the sources and post a summary."""
        order = self.lts_order_id
        components = self._lts_components()
        catalog = self._lts_catalog()
        content = document_blocks + [{'type': 'text', 'text': self._lts_context_text(mode, components, catalog)}]
        result = self._lts_call_claude(content, self._lts_system_prompt())
        positions = result.get('positions') or []
        if not positions:
            raise UserError(self.env._("Claude found nothing to take over from these documents."))
        stats = self._lts_apply_positions(positions, components, catalog)
        for source in sources:
            source.update({'lts_order_id': order.id, 'lts_updated_count': len(stats['updated']),
                           'lts_added_count': len(stats['added']), 'lts_review_count': len(stats['review'])})
        self.env['lts.quote.ai.source'].create(sources)
        self._lts_post_summary(sources, stats, result.get('notes') or '', skipped)

    # Helpers: what Claude receives

    @api.model
    def _lts_is_supported(self, attachment):
        return attachment.mimetype in SUPPORTED_MIMETYPES

    def _lts_system_prompt(self):
        rules = self.env['lts.quote.ai.rule'].search([('lts_kind', 'in', ('rule', 'example'))])
        parts = [SYSTEM_PROMPT]
        for kind, title in (('rule', 'Company rules'), ('example', 'Examples and special cases')):
            entries = rules.filtered(lambda r, kind=kind: r.lts_kind == kind)
            if entries:
                parts.append('%s:\n%s' % (title, '\n'.join(
                    '- %s: %s' % (rule.name, (rule.lts_text or '').strip()) for rule in entries)))
        return '\n\n'.join(parts)

    def _lts_components(self):
        """Component names in quotation order; 'Unassigned' always comes last."""
        components = self.env['lts.quote.ai.rule'].search([('lts_kind', '=', 'component')])
        return [(c.name.strip(), (c.lts_text or '').strip()) for c in components if c.name.strip()]

    def _lts_catalog(self):
        """Products Claude may assign, by id."""
        products = self.env['product.product'].search(
            [('sale_ok', '=', True)], limit=LTS_QUOTE_AI_MAX_PRODUCTS, order='default_code, name, id')
        return {product.id: product for product in products}

    def _lts_context_text(self, mode, components, catalog):
        currency = self.lts_order_id.currency_id.name
        lines = ['Mode: %s' % mode, '', 'Components (in quotation order):']
        lines += ['- %s%s' % (name, ': %s' % text if text else '') for name, text in components]
        lines += ['', 'Product catalog (id | reference | name | sales price %s):' % currency]
        lines += ['%s | %s | %s | %.2f' % (pid, product.default_code or '', product.name, product.lst_price)
                  for pid, product in catalog.items()] or ['(no products)']
        if mode == 'offers':
            lines += ['', 'Current draft lines (line_id | component | product | quantity | description | '
                          'purchase price | review note):']
            section = ''
            for line in self.lts_order_id.order_line.sorted('sequence'):
                if line.display_type == 'line_section':
                    section = line.name
                elif not line.display_type:
                    lines.append('%s | %s | %s | %s | %s | %s | %s' % (
                        line.id, section, line.product_id.display_name or '', line.product_uom_qty,
                        (line.name or '').replace('\n', ' / '),
                        '%.2f %s' % (line.lts_quote_ai_cost, line.lts_quote_ai_cost_currency or '')
                        if line.lts_quote_ai_cost else '', line.lts_quote_ai_review_note or ''))
        return '\n'.join(lines)

    def _lts_offer_blocks(self, attachments):
        """Message content for Claude: one block per file."""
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

    def _lts_call_claude(self, content, system_prompt):
        """Ask Claude for the positions; returns the parsed JSON ({'positions': [...], 'notes': '...'})."""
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
                system=system_prompt,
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
            raise UserError(self.env._("Claude declined to process these documents."))
        if response.stop_reason == 'max_tokens':
            raise UserError(self.env._("The documents are too long for one run. Select fewer files."))
        text = next((block.text for block in response.content if block.type == 'text'), '')
        try:
            return json.loads(text)
        except ValueError as error:
            raise UserError(self.env._("Claude returned an unexpected answer. Try again.")) from error

    # Helpers: applying Claude's answer

    def _lts_apply_positions(self, positions, components, catalog):
        """Update or add lines; returns {'updated': lines, 'added': lines, 'review': lines}."""
        order = self.lts_order_id
        component_names = [name for name, _text in components]
        by_lower = {name.lower(): name for name in component_names}
        item_lines = order.order_line.filtered(lambda line: not line.display_type)
        uom_unit = self.env.ref('uom.product_uom_unit')
        updated = self.env['sale.order.line']
        added_by_component = {}
        touched = set()

        for position in positions:
            component = by_lower.get((position.get('component') or '').strip().lower(), LTS_QUOTE_AI_UNASSIGNED)
            product = catalog.get(position.get('product_id') or 0, self.env['product.product'])
            line = item_lines.filtered(lambda l, pid=position.get('line_id'): l.id == pid)
            if position.get('action') == 'update' and line and line.id not in touched:
                touched.add(line.id)
                line.write(self._lts_line_vals(position, product, line))
                updated |= line
            else:
                vals = self._lts_line_vals(position, product, None)
                vals.update({'order_id': order.id, 'product_uom_id': product.uom_id.id or uom_unit.id})
                if position.get('action') == 'update':
                    vals['lts_quote_ai_review'] = True
                    vals['lts_quote_ai_review_note'] = self._lts_join_notes(
                        vals.get('lts_quote_ai_review_note'),
                        self.env._("Claude wanted to update a line that does not exist: added instead."))
                added_by_component.setdefault(component, []).append(vals)

        added = self._lts_insert_lines(added_by_component, component_names)
        changed = updated | added
        for line in changed.filtered(lambda l: not l.product_id and not l.price_unit):
            line.write({
                'lts_quote_ai_review': True,
                'lts_quote_ai_review_note': self._lts_join_notes(
                    line.lts_quote_ai_review_note, self.env._("Sales price to complete.")),
            })
        return {'updated': updated, 'added': added, 'review': changed.filtered('lts_quote_ai_review')}

    def _lts_line_vals(self, position, product, line):
        """Values for a new line (line is None) or for completing an existing one."""
        vals = {}
        description = (position.get('description') or '').strip()
        if product and not (line and line.product_id):
            vals['product_id'] = product.id
            if description:
                # Odoo 20 shows the product name next to the line description: keep only the extra text
                vals['name'] = '\n'.join(filter(None, [
                    product.get_product_multiline_description_sale(with_display_name=False), description]))
        elif description:
            vals['name'] = description
        elif not line:
            vals['name'] = self.env._("Position to complete")
        if line and line.product_id and product and product != line.product_id:
            position = dict(position, needs_review=True, review_reason=self._lts_join_notes(
                position.get('review_reason'),
                self.env._("Claude suggests the product %s instead.", product.display_name)))
        quantity = float(position.get('quantity') or 0.0)
        if quantity > 0:
            vals['product_uom_qty'] = quantity
        sales_price = float(position.get('sales_price') or 0.0)
        if sales_price > 0 and not product and not (line and line.product_id):
            vals['price_unit'] = sales_price
        unit_cost = float(position.get('unit_cost') or 0.0)
        if unit_cost > 0:
            vals['lts_quote_ai_cost'] = unit_cost
            vals['lts_quote_ai_cost_currency'] = (position.get('currency') or '').strip().upper()
        info = ' · '.join(filter(None, [(position.get('supplier') or '').strip(),
                                        (position.get('source') or '').strip()]))
        if info:
            vals['lts_quote_ai_supplier_info'] = info
        if position.get('needs_review'):
            vals['lts_quote_ai_review'] = True
            # the new reason replaces the old note: Claude saw it and repeats what still applies
            vals['lts_quote_ai_review_note'] = (
                (position.get('review_reason') or '').strip() or self.env._("Check this line."))
        elif line:
            vals['lts_quote_ai_review'] = False
            vals['lts_quote_ai_review_note'] = False
        return vals

    @api.model
    def _lts_join_notes(self, *notes):
        parts = []
        for note in notes:
            note = (note or '').strip()
            if note and note[-1] not in '.!?:;':
                note += '.'
            if note and note not in parts:
                parts.append(note)
        return ' '.join(parts)

    def _lts_insert_lines(self, added_by_component, component_names):
        """Create the new lines at the end of their component's section and keep the sections in order."""
        order = self.lts_order_id
        lines_model = self.env['sale.order.line']
        blocks = []  # [section name or None, section line or None, [lines]]
        for line in order.order_line.sorted('sequence'):
            if line.display_type == 'line_section':
                blocks.append([line.name, line, []])
            elif blocks:
                blocks[-1][2].append(line)
            else:
                blocks.append([None, None, [line]])

        ordered = component_names + [LTS_QUOTE_AI_UNASSIGNED]
        added = lines_model
        for component in sorted(added_by_component, key=ordered.index):
            new_lines = lines_model.create(added_by_component[component])
            added |= new_lines
            block = next((b for b in blocks if (b[0] or '').strip().lower() == component.lower()), None)
            if block:
                block[2].extend(new_lines)
                continue
            section = lines_model.create({'order_id': order.id, 'display_type': 'line_section', 'name': component})
            block = [component, section, list(new_lines)]
            position = len(blocks)
            for index, other in enumerate(blocks):
                if other[0] in ordered and ordered.index(other[0]) > ordered.index(component):
                    position = index
                    break
            blocks.insert(position, block)

        sequence = 0
        for _name, section, lines in blocks:
            for line in ([section] if section else []) + list(lines):
                sequence += 1
                if line.sequence != sequence:
                    line.sequence = sequence
        return added

    @api.model
    def _lts_line_label(self, line):
        return line.product_id.display_name or (line.name or '').split('\n')[0]

    def _lts_post_summary(self, sources, stats, notes, skipped):
        order = self.lts_order_id
        _ = self.env._
        body = Markup('<p><b>%s</b></p><p>%s</p>') % (
            _("Draft prepared by Claude (AI). Check every line before sending."),
            _("Documents: %(files)s. Lines completed: %(updated)s, lines added: %(added)s, to review: %(review)s.",
              files=', '.join(source['name'] for source in sources), updated=len(stats['updated']),
              added=len(stats['added']), review=len(stats['review'])),
        )
        if skipped:
            body += Markup('<p>%s</p>') % _("Already processed, skipped: %s", ', '.join(skipped))
        if stats['review']:
            items = Markup('').join(
                Markup('<li>%s: %s</li>') % (self._lts_line_label(line), line.lts_quote_ai_review_note or '')
                for line in stats['review'])
            body += Markup('<p><b>%s</b></p><ul>%s</ul>') % (_("To review:"), items)
        if notes.strip():
            body += Markup('<p><b>%s</b><br/>%s</p>') % (
                _("Notes from Claude:"), Markup('<br/>').join(notes.strip().splitlines()))
        currencies = sorted(set(order.order_line.mapped('lts_quote_ai_cost_currency')) - {False, '',
                                                                                          order.currency_id.name})
        if currencies:
            body += Markup('<p>%s</p>') % _(
                "Some purchase prices are in %(currencies)s, not in %(currency)s. They were not converted.",
                currencies=', '.join(currencies), currency=order.currency_id.name)
        order.message_post(body=body)
