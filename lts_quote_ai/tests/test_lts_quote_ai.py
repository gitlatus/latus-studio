# -*- coding: utf-8 -*-
import base64
import io
from unittest.mock import patch

import openpyxl

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.lts_quote_ai.wizard.lts_quote_ai_wizard import LtsQuoteAiWizard

CALL = 'odoo.addons.lts_quote_ai.wizard.lts_quote_ai_wizard.LtsQuoteAiWizard._lts_call_claude'


def _position(**values):
    """A position as Claude returns it, with neutral defaults."""
    position = {
        'action': 'add', 'line_id': 0, 'component': '', 'description': '', 'product_id': 0, 'quantity': 1,
        'unit_cost': 0, 'currency': '', 'sales_price': 0, 'supplier': '', 'source': '',
        'needs_review': False, 'review_reason': '',
    }
    position.update(values)
    return position


@tagged('post_install', '-at_install')
class TestLtsQuoteAi(TransactionCase):
    """Claude is simulated in these tests; no request leaves Odoo."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rules = cls.env['lts.quote.ai.rule']
        rules.search([]).action_archive()
        rules.create([
            {'lts_kind': 'component', 'sequence': 10, 'name': 'Chassis'},
            {'lts_kind': 'component', 'sequence': 20, 'name': 'Body'},
            {'lts_kind': 'component', 'sequence': 30, 'name': 'Lift'},
            {'lts_kind': 'component', 'sequence': 40, 'name': 'Accessories'},
            {'lts_kind': 'rule', 'name': 'Chassis rule', 'lts_text': 'Summarise the chassis in one line.'},
            {'lts_kind': 'example', 'name': 'Garage format', 'lts_text': 'Fleet discount applies to the van.'},
            {'lts_kind': 'rule', 'name': 'Old rule', 'lts_text': 'Never send this.', 'active': False},
        ])
        cls.partner = cls.env['res.partner'].create({'name': 'Quote AI test customer'})
        cls.box = cls.env['product.product'].create({
            'name': 'Box body KF-42', 'default_code': 'KF42', 'list_price': 24900, 'sale_ok': True})
        cls.lift = cls.env['product.product'].create({
            'name': 'Tail lift 750 kg', 'default_code': 'HB750', 'list_price': 6480, 'sale_ok': True})
        cls.salesman = new_test_user(cls.env, login='lts_quote_ai_salesman', groups='sales_team.group_sale_salesman')
        cls.env = cls.env(user=cls.salesman)

    # helpers

    def _from_conversation(self, positions, notes=''):
        wizard = self.env['lts.quote.ai.wizard'].create({
            'lts_mode': 'conversation', 'lts_partner_id': self.partner.id,
            'lts_conversation': 'Customer needs a 3.5 t van with a 4.2 m box body and a tail lift.',
        })
        with patch(CALL, return_value={'positions': positions, 'notes': notes}) as call:
            action = wizard.action_generate()
        return self.env['sale.order'].browse(action['res_id']), call

    def _draft(self):
        order, _call = self._from_conversation([
            _position(component='Chassis', description='Van 3.5 t, automatic', needs_review=True,
                      review_reason='Wheelbase unknown.'),
            _position(component='Body', product_id=self.box.id),
            _position(component='Lift', product_id=self.lift.id),
        ])
        return order

    def _attach(self, order, name, raw, mimetype='text/plain'):
        return self.env['ir.attachment'].create({
            'name': name, 'raw': raw, 'mimetype': mimetype, 'res_model': 'sale.order', 'res_id': order.id})

    def _process_offers(self, order, positions, notes=''):
        action = order.action_lts_quote_ai_open_wizard()
        wizard = self.env['lts.quote.ai.wizard'].with_context(action['context']).create({})
        with patch(CALL, return_value={'positions': positions, 'notes': notes}) as call:
            wizard.action_generate()
        return call

    def _layout(self, order):
        return [(line.display_type or 'item', line.product_id.name or (line.name or '').split('\n')[0])
                for line in order.order_line.sorted('sequence')]

    # 1. draft from the conversation summary

    def test_conversation_creates_structured_draft(self):
        order, call = self._from_conversation([
            _position(component='Lift', product_id=self.lift.id),
            _position(component='Chassis', description='Van 3.5 t, automatic', needs_review=True,
                      review_reason='Wheelbase unknown.'),
            _position(component='Body', product_id=self.box.id, description='Side door to be decided'),
        ])
        self.assertEqual(order.partner_id, self.partner)
        self.assertEqual(order.state, 'draft')
        self.assertEqual(self._layout(order), [
            ('line_section', 'Chassis'), ('item', 'Van 3.5 t, automatic'),
            ('line_section', 'Body'), ('item', 'Box body KF-42'),
            ('line_section', 'Lift'), ('item', 'Tail lift 750 kg'),
        ])
        box_line = order.order_line.filtered(lambda line: line.product_id == self.box)
        self.assertEqual(box_line.price_unit, 24900)
        self.assertEqual(box_line.name, 'Side door to be decided')
        self.assertFalse(box_line.lts_quote_ai_review)
        van_line = order.order_line.filtered(lambda line: line.name == 'Van 3.5 t, automatic')
        self.assertEqual(van_line.price_unit, 0)
        self.assertTrue(van_line.lts_quote_ai_review)
        self.assertIn('Wheelbase unknown.', van_line.lts_quote_ai_review_note)
        self.assertIn('Sales price to complete.', van_line.lts_quote_ai_review_note)
        self.assertEqual(order.lts_quote_ai_source_ids.lts_kind, 'conversation')
        content, system_prompt = call.call_args.args
        self.assertIn('Customer needs a 3.5 t van', content[0]['text'])
        self.assertIn('Mode: conversation', content[-1]['text'])
        self.assertIn('%s | KF42 | Box body KF-42 | 24900.00' % self.box.id, content[-1]['text'])
        self.assertIn('Summarise the chassis in one line.', system_prompt)
        self.assertIn('Fleet discount applies to the van.', system_prompt)
        self.assertNotIn('Never send this.', system_prompt)

    def test_conversation_needs_customer_and_text(self):
        wizard = self.env['lts.quote.ai.wizard'].create({'lts_mode': 'conversation', 'lts_conversation': 'x'})
        with self.assertRaises(UserError):
            wizard.action_generate()

    # 2. completing the draft with supplier offers

    def test_offers_complete_and_extend_the_draft(self):
        order = self._draft()
        van_line = order.order_line.filtered(lambda line: line.name == 'Van 3.5 t, automatic')
        self._attach(order, 'chassis.txt', b'Van L3H2 automatic, CHF 41184')
        call = self._process_offers(order, [
            _position(action='update', line_id=van_line.id, component='Chassis',
                      description='Van L3H2, 2.2 diesel, automatic\n- Air conditioning\n- Rear camera',
                      unit_cost=44514, currency='chf', supplier='Garage', source='chassis.txt'),
            _position(component='Accessories', description='Transfer and registration', unit_cost=750,
                      currency='CHF', supplier='Garage', source='chassis.txt'),
            _position(component='Body', description='Side door right 800 mm', unit_cost=1290, currency='CHF',
                      supplier='Box supplier', source='box.pdf, p. 1', needs_review=True,
                      review_reason='Customer has not decided yet.'),
            _position(component='Paint shop', description='Branding foil', unit_cost=300, currency='CHF'),
        ])
        context_text = call.call_args.args[0][-1]['text']
        self.assertIn('Mode: offers', context_text)
        self.assertIn('%s | Chassis |  | 1.0 | Van 3.5 t, automatic' % van_line.id, context_text)

        self.assertEqual(self._layout(order), [
            ('line_section', 'Chassis'), ('item', 'Van L3H2, 2.2 diesel, automatic'),
            ('line_section', 'Body'), ('item', 'Box body KF-42'), ('item', 'Side door right 800 mm'),
            ('line_section', 'Lift'), ('item', 'Tail lift 750 kg'),
            ('line_section', 'Accessories'), ('item', 'Transfer and registration'),
            ('line_section', 'Unassigned'), ('item', 'Branding foil'),
        ])
        self.assertEqual(van_line.lts_quote_ai_cost, 44514)
        self.assertEqual(van_line.lts_quote_ai_cost_currency, 'CHF')
        self.assertEqual(van_line.lts_quote_ai_supplier_info, 'Garage · chassis.txt')
        self.assertEqual(van_line.lts_quote_ai_review_note, 'Sales price to complete.')
        side_door = order.order_line.filtered(lambda line: line.name == 'Side door right 800 mm')
        self.assertEqual(side_door.price_unit, 0)
        self.assertIn('Customer has not decided yet.', side_door.lts_quote_ai_review_note)
        source = order.lts_quote_ai_source_ids.filtered(lambda s: s.lts_kind == 'offer')
        self.assertEqual((source.name, source.lts_updated_count, source.lts_added_count),
                         ('chassis.txt', 1, 3))

    def test_update_replaces_review_note(self):
        order = self._draft()
        van_line = order.order_line.filtered(lambda line: line.name == 'Van 3.5 t, automatic')
        self._attach(order, 'chassis.txt', b'Van offer')
        self._process_offers(order, [
            _position(action='update', line_id=van_line.id, component='Chassis', description='Van L3H2',
                      unit_cost=44514, currency='CHF', needs_review=True, review_reason='Gross weight missing.'),
        ])
        self.assertEqual(van_line.lts_quote_ai_review_note, 'Gross weight missing. Sales price to complete.')

    def test_update_sets_product_and_its_price(self):
        order, _call = self._from_conversation([_position(component='Body', description='Box body about 4.2 m')])
        box_line = order.order_line.filtered(lambda line: not line.display_type)
        self._attach(order, 'box.pdf', b'%PDF-1.4 box')
        self._process_offers(order, [
            _position(action='update', line_id=box_line.id, component='Body', product_id=self.box.id,
                      unit_cost=18876.5, currency='CHF', supplier='Box supplier', source='box.pdf, p. 1'),
        ])
        self.assertEqual(box_line.product_id, self.box)
        self.assertEqual(box_line.price_unit, 24900)
        self.assertEqual(box_line.lts_quote_ai_cost, 18876.5)
        self.assertFalse(box_line.lts_quote_ai_review)

    def test_rule_based_sales_price(self):
        order, _call = self._from_conversation([
            _position(component='Chassis', description='Van', unit_cost=41184, currency='CHF', sales_price=42184),
        ])
        van_line = order.order_line.filtered(lambda line: not line.display_type)
        self.assertEqual(van_line.price_unit, 42184)
        self.assertFalse(van_line.lts_quote_ai_review)

    def test_unknown_line_id_is_added_for_review(self):
        order = self._draft()
        self._attach(order, 'offer.txt', b'offer')
        self._process_offers(order, [
            _position(action='update', line_id=999999, component='Lift', description='Lift preparation'),
        ])
        line = order.order_line.filtered(lambda line: line.name == 'Lift preparation')
        self.assertTrue(line.lts_quote_ai_review)
        self.assertIn('does not exist', line.lts_quote_ai_review_note)

    # duplicates

    def test_same_file_is_not_processed_twice(self):
        order = self._draft()
        self._attach(order, 'chassis.txt', b'Van offer A-7741')
        self._process_offers(order, [_position(component='Accessories', description='Transfer')])
        lines_before = order.order_line

        # the button no longer proposes the processed file
        action = order.action_lts_quote_ai_open_wizard()
        self.assertEqual(action['context']['default_lts_attachment_ids'], [])

        # selecting it again, even uploaded a second time under another name, changes nothing
        copy = self._attach(order, 'chassis (1).txt', b'Van offer A-7741')
        wizard = self.env['lts.quote.ai.wizard'].create({
            'lts_mode': 'offers', 'lts_order_id': order.id,
            'lts_attachment_ids': [(6, 0, copy.ids)],
        })
        with patch(CALL) as call, self.assertRaises(UserError):
            wizard.action_generate()
        call.assert_not_called()
        self.assertEqual(order.order_line, lines_before)

    def test_new_file_processed_and_known_file_skipped(self):
        order = self._draft()
        first = self._attach(order, 'chassis.txt', b'Van offer A-7741')
        self._process_offers(order, [_position(component='Accessories', description='Transfer')])
        second = self._attach(order, 'box.txt', b'Box offer K-2291')
        wizard = self.env['lts.quote.ai.wizard'].create({
            'lts_mode': 'offers', 'lts_order_id': order.id, 'lts_attachment_ids': [(6, 0, (first | second).ids)],
        })
        with patch(CALL, return_value={'positions': [_position(component='Body', description='Side door')],
                                       'notes': ''}) as call:
            wizard.action_generate()
        files = [block['text'] for block in call.call_args.args[0] if block.get('text', '').startswith('File:')]
        self.assertEqual(files, ['File: box.txt'])
        self.assertIn('Already processed, skipped: chassis.txt', order.message_ids[0].body)
        self.assertEqual(sorted(order.lts_quote_ai_source_ids.mapped('name')),
                         ['Conversation summary', 'box.txt', 'chassis.txt'])

    # guards and file handling

    def test_confirmed_order_is_refused(self):
        order = self._draft()
        self._attach(order, 'offer.txt', b'offer')
        action = order.action_lts_quote_ai_open_wizard()
        wizard = self.env['lts.quote.ai.wizard'].with_context(action['context']).create({})
        order.state = 'sale'
        with self.assertRaises(UserError):
            wizard.action_generate()

    def test_missing_api_key(self):
        self.env['ir.config_parameter'].sudo().set_str('lts_quote_ai.anthropic_api_key', '')
        wizard = self.env['lts.quote.ai.wizard'].create({
            'lts_mode': 'conversation', 'lts_partner_id': self.partner.id, 'lts_conversation': 'Van'})
        with self.assertRaises(UserError):
            wizard.action_generate()

    def test_nothing_found(self):
        wizard = self.env['lts.quote.ai.wizard'].create({
            'lts_mode': 'conversation', 'lts_partner_id': self.partner.id, 'lts_conversation': 'Hello'})
        with patch.object(LtsQuoteAiWizard, '_lts_call_claude', return_value={'positions': [], 'notes': ''}):
            with self.assertRaises(UserError):
                wizard.action_generate()

    def test_content_blocks(self):
        order = self._draft()
        workbook = openpyxl.Workbook()
        workbook.active.title = 'Offer'
        workbook.active.append(['Code', 'Text', 'Price'])
        workbook.active.append(['A1', 'Chassis', 42900])
        buffer = io.BytesIO()
        workbook.save(buffer)
        excel = self._attach(order, 'offer.xlsx', buffer.getvalue(),
                             'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        pdf = self._attach(order, 'offer.pdf', b'%PDF-1.4 test', 'application/pdf')
        zipped = self._attach(order, 'archive.zip', b'PK', 'application/zip')
        self.assertEqual(set(order.action_lts_quote_ai_open_wizard()['context']['default_lts_attachment_ids']),
                         set((excel | pdf).ids))
        wizard = self.env['lts.quote.ai.wizard']
        content = wizard._lts_offer_blocks(excel | pdf)
        texts = '\n'.join(block.get('text', '') for block in content)
        self.assertIn('Sheet: Offer\nCode\tText\tPrice\nA1\tChassis\t42900', texts)
        document = next(block for block in content if block['type'] == 'document')
        self.assertEqual(base64.b64decode(document['source']['data']), b'%PDF-1.4 test')
        with self.assertRaises(UserError):
            wizard._lts_offer_blocks(zipped)
