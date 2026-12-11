# -*- coding: utf-8 -*-
from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    lts_quote_ai_supplier_info = fields.Char(
        string='Supplier / Cost',
        copy=False,
        help='Internal only, not printed on the quotation: supplier, source file and purchase price '
             'of a line drafted by Claude.')
