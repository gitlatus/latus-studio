# -*- coding: utf-8 -*-
from odoo import fields, models

LTS_STUDIO_STATES = [
    ('draft', 'Draft'),
    ('submitted', 'Submitted'),
    ('in_review', 'In Review'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
]


class ProjectTask(models.Model):
    _inherit = 'project.task'

    lts_studio_request = fields.Boolean(
        string='Studio Request',
        index=True,
        copy=False,
        help='Marks this task as a Latus Studio request.',
    )
    lts_studio_state = fields.Selection(
        selection=LTS_STUDIO_STATES,
        string='Request Status',
        default='draft',
        tracking=True,
        copy=False,
    )
