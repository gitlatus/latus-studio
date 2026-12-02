# -*- coding: utf-8 -*-
from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    lts_studio_github_repo = fields.Char(
        string='GitHub Repository',
        help='Repository for Latus Studio requests of this project, as owner/name, e.g. gitlatus/latus-studio.',
    )
    lts_studio_portal_target = fields.Boolean(
        string='Customers Choose Target in Portal',
        help='If set, customers can pre-select the target (development branch or staging) when they create a '
             'request in the portal. Latus confirms or changes it when handing the request over to the agent.',
    )
