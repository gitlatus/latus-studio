# -*- coding: utf-8 -*-
from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    lts_quote_ai_source_ids = fields.One2many(
        'lts.quote.ai.source', 'lts_order_id', string='AI Sources',
        help='Conversation summaries and supplier offers Claude has processed for this quotation.')

    def action_lts_quote_ai_open_wizard(self):
        """Open the dialog that adds the supplier offers attached to this quotation to its lines."""
        self.ensure_one()
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', 'sale.order'), ('res_id', '=', self.id),
        ])
        wizard_model = self.env['lts.quote.ai.wizard']
        processed = set(self.lts_quote_ai_source_ids.mapped('lts_checksum'))
        new_offers = attachments.filtered(lambda a: wizard_model._lts_is_supported(a) and a.checksum not in processed)
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Add Supplier Offers (AI)"),
            'res_model': 'lts.quote.ai.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_lts_mode': 'offers',
                'default_lts_order_id': self.id,
                'default_lts_attachment_ids': new_offers.ids,
            },
        }
