# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    lts_email_secondary = fields.Char(string='Second Email')
    lts_birthday = fields.Date(string='Birthday')
    lts_employee_count = fields.Integer(string='Number of Employees')
