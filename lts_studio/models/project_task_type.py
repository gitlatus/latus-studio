# -*- coding: utf-8 -*-
from odoo import fields, models

from .project_task import LTS_STUDIO_STATES


class ProjectTaskType(models.Model):
    _inherit = 'project.task.type'

    lts_studio_state = fields.Selection(
        selection=LTS_STUDIO_STATES,
        string='Latus Studio Status',
        help='Latus Studio requests with this status are moved to this stage automatically.',
    )
