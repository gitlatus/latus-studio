# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    lts_customer_number = fields.Char(string='Customer Number', copy=False)
