# -*- coding: utf-8 -*-
import requests
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import html2plaintext

LTS_STUDIO_STATES = [
    ('draft', 'Draft'),
    ('submitted', 'Submitted'),
    ('in_review', 'In Review'),
    ('approved', 'Approved'),
    ('in_progress', 'In Progress'),
    ('rejected', 'Rejected'),
]

LTS_STUDIO_REVIEW_STATES = ('approved', 'in_progress', 'rejected')

LTS_STUDIO_GITHUB_API = 'https://api.github.com'
LTS_STUDIO_TOKEN_PARAM = 'lts_studio.github_token'
LTS_STUDIO_AGENT_COMMENT = '@claude Bitte umsetzen.'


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
    lts_studio_github_issue_url = fields.Char(
        string='GitHub Issue',
        readonly=True,
        copy=False,
        help='Issue created when the request was handed over to the agent.',
    )

    def _lts_studio_check_reviewer(self, vals_list):
        """Only reviewers may approve, reject or hand over. The check uses the logged-in user, also under sudo()."""
        if any(vals.get('lts_studio_state') in LTS_STUDIO_REVIEW_STATES for vals in vals_list) \
                and not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve, reject or hand over a request.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._lts_studio_check_reviewer(vals_list)
        return super().create(vals_list)

    def write(self, vals):
        self._lts_studio_check_reviewer([vals])
        return super().write(vals)

    # ------------------------------------------------------------------
    # Hand-over to the Claude agent (GitHub issue + "@claude" comment)
    # ------------------------------------------------------------------

    def _lts_studio_github_post(self, token, path, payload):
        response = requests.post(
            f'{LTS_STUDIO_GITHUB_API}{path}',
            json=payload,
            headers={
                'Authorization': f'Bearer {token}',
                'Accept': 'application/vnd.github+json',
                'X-GitHub-Api-Version': '2022-11-28',
            },
            timeout=30,
        )
        if response.status_code != 201:
            try:
                message = response.json().get('message')
            except ValueError:
                message = response.text[:200]
            raise UserError(_('GitHub refused the request (%(status)s): %(message)s',
                              status=response.status_code, message=message))
        return response.json()

    def _lts_studio_issue_body(self):
        self.ensure_one()
        link = f'{self.get_base_url()}/mail/view?model=project.task&res_id={self.id}'
        description = html2plaintext(self.description or '').strip() or '-'
        return (
            f'Anfrage aus Latus Studio (Odoo-Aufgabe {self.id}, Projekt «{self.project_id.name}»).\n\n'
            f'## Beschreibung\n\n{description}\n\n'
            f'---\nOdoo: {link}\n'
        )

    def action_lts_studio_send_to_agent(self):
        """Create a GitHub issue for this approved request and ask the Claude agent to implement it."""
        self.ensure_one()
        if not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve, reject or hand over a request.'))
        if not self.lts_studio_request or self.lts_studio_state != 'approved':
            raise UserError(_('Only approved requests can be handed over to the agent.'))
        repo = (self.project_id.lts_studio_github_repo or '').strip()
        if not repo:
            raise UserError(_('Set the GitHub repository on the project first (Project > Settings > Latus Studio).'))
        token = self.env['ir.config_parameter'].sudo().get_str(LTS_STUDIO_TOKEN_PARAM).strip()
        if not token:
            raise UserError(_('The GitHub token is missing (system parameter %s).', LTS_STUDIO_TOKEN_PARAM))

        issue = self._lts_studio_github_post(token, f'/repos/{repo}/issues', {
            'title': self.name,
            'body': self._lts_studio_issue_body(),
        })
        self._lts_studio_github_post(token, f'/repos/{repo}/issues/{issue["number"]}/comments', {
            'body': LTS_STUDIO_AGENT_COMMENT,
        })
        self.write({
            'lts_studio_github_issue_url': issue['html_url'],
            'lts_studio_state': 'in_progress',
        })
        self.message_post(body=Markup('%s <a href="%s" target="_blank">%s</a>') % (
            _('Handed over to the agent:'), issue['html_url'], issue['html_url']))
        return True
