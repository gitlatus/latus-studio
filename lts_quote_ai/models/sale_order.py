# -*- coding: utf-8 -*-
from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_lts_quote_ai_open_wizard(self):
        """Open the dialog that turns the supplier offers attached to this quotation into draft lines."""
        self.ensure_one()
        attachments = self.env['ir.attachment'].search([
            ('res_model', '=', 'sale.order'), ('res_id', '=', self.id),
        ])
        wizard_model = self.env['lts.quote.ai.wizard']
        supported = attachments.filtered(wizard_model._lts_is_supported)
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Quote from Supplier Offers"),
            'res_model': 'lts.quote.ai.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_lts_order_id': self.id,
                'default_lts_attachment_ids': supported.ids,
            },
        }
