# -*- coding: utf-8 -*-
import base64
import io
from unittest.mock import patch

import openpyxl

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.lts_quote_ai.wizard.lts_quote_ai_wizard import LtsQuoteAiWizard

STRUCTURE = """Base vehicle
- Chassis
- Vehicle options
Refrigeration
- Refrigeration unit
- Installation
Delivery and services"""

# Simulated Claude answer; no real API call is made in these tests.
CLAUDE_RESULT = {
    'lines': [
        {'section': 'Refrigeration', 'subsection': 'Installation', 'description': 'Mounting', 'quantity': 9,
         'unit_cost': 95.0, 'currency': 'EUR', 'supplier': 'Frigotec', 'source': 'q.pdf, p. 1'},
        {'section': 'Base vehicle', 'subsection': 'Chassis', 'description': 'Van L3H2', 'quantity': 1,
         'unit_cost': 41184.0, 'currency': 'CHF', 'supplier': 'Garage', 'source': 'a.xlsx, Angebot'},
        {'section': 'Delivery and services', 'subsection': '', 'description': 'Transport', 'quantity': 1,
         'unit_cost': 450.0, 'currency': 'CHF', 'supplier': 'Isobox', 'source': 'o.pdf, p. 1'},
        {'section': 'Paint shop', 'subsection': 'Foil', 'description': 'Branding foil', 'quantity': 1,
         'unit_cost': 300.0, 'currency': 'CHF', 'supplier': 'Isobox', 'source': 'o.pdf, p. 1'},
        {'section': 'Refrigeration', 'subsection': 'Refrigeration unit', 'description': 'FT-350', 'quantity': 1,
         'unit_cost': 6980.0, 'currency': 'EUR', 'supplier': 'Frigotec', 'source': 'q.pdf, p. 1'},
    ],
    'notes': 'Frigotec prices are in EUR.\nProject discount of 5 % not applied.',
}


@tagged('post_install', '-at_install')
class TestLtsQuoteAi(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.salesman = new_test_user(cls.env, login='lts_quote_ai_salesman', groups='sales_team.group_sale_salesman')
        partner = cls.env['res.partner'].create({'name': 'Quote AI test customer'})
        cls.env = cls.env(user=cls.salesman)
        cls.order = cls.env['sale.order'].create({'partner_id': partner.id})
        cls.offer = cls.env['ir.attachment'].create({
            'name': 'offer.csv', 'raw': b'item;qty;price\nbox;1;100', 'mimetype': 'text/csv',
            'res_model': 'sale.order', 'res_id': cls.order.id,
        })

    def _wizard(self, **vals):
        action = self.order.action_lts_quote_ai_open_wizard()
        return self.env['lts.quote.ai.wizard'].with_context(action['context']).create(
            dict({'lts_structure': STRUCTURE}, **vals))

    def test_wizard_preselects_supported_attachments(self):
        self.env['ir.attachment'].create({
            'name': 'archive.zip', 'raw': b'PK', 'mimetype': 'application/zip',
            'res_model': 'sale.order', 'res_id': self.order.id,
        })
        self.assertEqual(self._wizard().lts_attachment_ids, self.offer)

    def test_parse_structure(self):
        structure = self.env['lts.quote.ai.wizard']._lts_parse_structure(STRUCTURE + '\n\n  - \n')
        self.assertEqual(structure, [
            ('Base vehicle', ['Chassis', 'Vehicle options']),
            ('Refrigeration', ['Refrigeration unit', 'Installation']),
            ('Delivery and services', []),
        ])

    def test_lines_follow_structure_with_markup(self):
        wizard = self._wizard(lts_markup_percent=10)
        with patch.object(LtsQuoteAiWizard, '_lts_call_claude', return_value=CLAUDE_RESULT):
            wizard.action_generate()
        lines = self.order.order_line.sorted('sequence')
        self.assertEqual(
            [(line.display_type or 'item', line.name.split('\n')[0]) for line in lines],
            [
                ('line_section', 'Base vehicle'), ('line_subsection', 'Chassis'), ('item', 'Van L3H2'),
                ('line_section', 'Refrigeration'), ('line_subsection', 'Refrigeration unit'), ('item', 'FT-350'),
                ('line_subsection', 'Installation'), ('item', 'Mounting'),
                ('line_section', 'Delivery and services'), ('item', 'Transport'),
                ('line_section', 'Unassigned'), ('item', 'Branding foil'),
            ])
        mounting = lines.filtered(lambda line: line.name.startswith('Mounting'))
        self.assertEqual(mounting.product_uom_qty, 9)
        self.assertAlmostEqual(mounting.price_unit, 104.5)
        # supplier and cost stay internal, out of the description printed for the customer
        self.assertEqual(mounting.name, 'Mounting')
        self.assertEqual(mounting.lts_quote_ai_supplier_info, 'Frigotec · q.pdf, p. 1 · cost 95.00 EUR')
        self.assertEqual(mounting.parent_id.name, 'Installation')
        self.assertEqual(mounting.parent_id.parent_id.name, 'Refrigeration')

    def test_summary_in_chatter(self):
        wizard = self._wizard()
        with patch.object(LtsQuoteAiWizard, '_lts_call_claude', return_value=CLAUDE_RESULT):
            wizard.action_generate()
        body = self.order.message_ids[0].body
        self.assertIn('Claude (AI)', body)
        self.assertIn('Project discount of 5 % not applied.', body)
        self.assertIn('EUR', body)

    def test_existing_lines_are_kept(self):
        self.env['sale.order.line'].create({
            'order_id': self.order.id, 'display_type': 'line_note', 'name': 'Keep me', 'sequence': 50})
        wizard = self._wizard()
        with patch.object(LtsQuoteAiWizard, '_lts_call_claude', return_value=CLAUDE_RESULT):
            wizard.action_generate()
        lines = self.order.order_line.sorted('sequence')
        self.assertEqual(lines[0].name, 'Keep me')
        self.assertTrue(all(line.sequence > 50 for line in lines[1:]))

    def test_no_items_found(self):
        wizard = self._wizard()
        with patch.object(LtsQuoteAiWizard, '_lts_call_claude', return_value={'lines': [], 'notes': ''}):
            with self.assertRaises(UserError):
                wizard.action_generate()
        self.assertFalse(self.order.order_line)

    def test_missing_api_key(self):
        self.env['ir.config_parameter'].sudo().set_str('lts_quote_ai.anthropic_api_key', '')
        with self.assertRaises(UserError):
            self._wizard().action_generate()

    def test_confirmed_order_is_refused(self):
        wizard = self._wizard()
        self.order.state = 'sale'
        with self.assertRaises(UserError):
            wizard.action_generate()

    def test_content_blocks(self):
        workbook = openpyxl.Workbook()
        workbook.active.title = 'Offer'
        workbook.active.append(['Code', 'Text', 'Price'])
        workbook.active.append(['A1', 'Chassis', 42900])
        buffer = io.BytesIO()
        workbook.save(buffer)
        excel = self.env['ir.attachment'].create({
            'name': 'offer.xlsx', 'raw': buffer.getvalue(), 'res_model': 'sale.order', 'res_id': self.order.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })
        pdf = self.env['ir.attachment'].create({
            'name': 'offer.pdf', 'raw': b'%PDF-1.4 test', 'mimetype': 'application/pdf',
            'res_model': 'sale.order', 'res_id': self.order.id,
        })
        wizard = self._wizard()
        wizard.lts_attachment_ids = excel | pdf
        content = wizard._lts_build_content(wizard._lts_parse_structure(STRUCTURE))
        texts = '\n'.join(block.get('text', '') for block in content)
        self.assertIn('Sheet: Offer\nCode\tText\tPrice\nA1\tChassis\t42900', texts)
        document = next(block for block in content if block['type'] == 'document')
        self.assertEqual(base64.b64decode(document['source']['data']), b'%PDF-1.4 test')
        self.assertIn('  - Refrigeration unit', content[-1]['text'])
