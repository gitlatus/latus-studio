# -*- coding: utf-8 -*-
from odoo import fields, models

from ..models.project_task import LTS_STUDIO_TARGETS


class LtsStudioHandover(models.TransientModel):
    _name = 'lts.studio.handover'
    _description = 'Latus Studio: hand a request over to the agent'

    task_id = fields.Many2one('project.task', string='Request', required=True, ondelete='cascade')
    target = fields.Selection(selection=LTS_STUDIO_TARGETS, string='Target', required=True, default='dev')

    def action_confirm(self):
        self.ensure_one()
        self.task_id.lts_studio_target = self.target
        return self.task_id.action_lts_studio_send_to_agent()
