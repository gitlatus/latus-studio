# -*- coding: utf-8 -*-
from odoo import fields, models


class LtsQuoteAiSource(models.Model):
    _name = 'lts.quote.ai.source'
    _description = 'Document processed by Claude for a quotation'
    _order = 'id desc'

    lts_order_id = fields.Many2one(
        'sale.order', string='Quotation', required=True, ondelete='cascade', index=True,
        help='Quotation the document was processed for.')
    name = fields.Char(string='Document', required=True, help='File name, or "Conversation summary".')
    lts_kind = fields.Selection(
        selection=[('conversation', 'Conversation summary'), ('offer', 'Supplier offer')],
        string='Type', required=True, help='What the document was.')
    lts_checksum = fields.Char(
        string='Checksum', required=True, index=True,
        help='SHA-1 of the content. The same content is not processed twice for one quotation.')
    lts_updated_count = fields.Integer(string='Lines Updated', help='Existing lines completed from this document.')
    lts_added_count = fields.Integer(string='Lines Added', help='New lines proposed from this document.')
    lts_review_count = fields.Integer(string='To Review', help='Lines from this document that need a manual check.')
