# -*- coding: utf-8 -*-
from odoo import fields, models


class LtsQuoteAiRule(models.Model):
    _name = 'lts.quote.ai.rule'
    _description = 'Rule or example for AI quotation drafts'
    _order = 'lts_kind, sequence, id'

    name = fields.Char(
        string='Title', required=True,
        help='Components: the section name used on the quotation. Rules and examples: a short title.')
    lts_kind = fields.Selection(
        selection=[('component', 'Component'), ('rule', 'Rule'), ('example', 'Example')],
        string='Type', required=True, default='rule',
        help='Component: a section of the quotation (in this order). Rule: an instruction for Claude. '
             'Example: how to read a supplier format or handle a special case.')
    sequence = fields.Integer(string='Sequence', default=10, help='Order of components and rules.')
    active = fields.Boolean(string='Active', default=True, help='Inactive entries are not sent to Claude.')
    lts_text = fields.Text(
        string='Instructions',
        help='Plain text for Claude. Components: what belongs to this component.')
