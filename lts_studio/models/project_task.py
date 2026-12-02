# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError

LTS_STUDIO_STATES = [
    ('draft', 'Draft'),
    ('submitted', 'Submitted'),
    ('in_review', 'In Review'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
]

LTS_STUDIO_REVIEW_STATES = ('approved', 'rejected')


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

    def _lts_studio_check_reviewer(self, vals_list):
        """Only reviewers may approve or reject. The check uses the logged-in user, also under sudo()."""
        if any(vals.get('lts_studio_state') in LTS_STUDIO_REVIEW_STATES for vals in vals_list) \
                and not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve or reject a request.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._lts_studio_check_reviewer(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        self._lts_studio_check_reviewer([vals])
        return super().write(vals)
