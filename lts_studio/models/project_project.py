# -*- coding: utf-8 -*-
from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    lts_studio_github_repo = fields.Char(
        string='GitHub Repository',
        help='Repository for Latus Studio requests of this project, as owner/name, e.g. gitlatus/latus-studio.',
    )
