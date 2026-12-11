# -*- coding: utf-8 -*-
from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    lts_quote_ai_supplier_info = fields.Char(
        string='Supplier / Cost',
        copy=False,
        help='Internal only, not printed on the quotation: supplier, source file and purchase price '
             'of a line drafted by Claude.')
    lts_quote_ai_cost = fields.Float(
        string='Purchase Price', copy=False, digits='Product Price',
        help='Internal only: supplier net price per unit read by Claude, in the currency shown next to it.')
    lts_quote_ai_cost_currency = fields.Char(
        string='Purchase Currency', copy=False, help='ISO code of the purchase price, e.g. CHF or EUR.')
    lts_quote_ai_review = fields.Boolean(
        string='To Review', copy=False,
        help='Claude or Odoo marked this line for a manual check. Untick it once checked.')
    lts_quote_ai_review_note = fields.Char(
        string='Review Note', copy=False, help='Why this line needs a manual check.')
