# -*- coding: utf-8 -*-
import logging
import re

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
    ('done', 'Done'),
    ('rejected', 'Rejected'),
]

LTS_STUDIO_REVIEW_STATES = ('approved', 'in_progress', 'done', 'rejected')

_logger = logging.getLogger(__name__)

LTS_STUDIO_ISSUE_URL_RE = re.compile(r'^https://github\.com/(?P<repo>[^/]+/[^/]+)/issues/(?P<number>\d+)/?$')
LTS_STUDIO_GITHUB_API = 'https://api.github.com'
LTS_STUDIO_TOKEN_PARAM = 'lts_studio.github_token'
LTS_STUDIO_AGENT_COMMENT = '@claude Bitte umsetzen.'

# Where the agent's change ends up. Prod is deliberately never an option: only Latus deploys to production.
LTS_STUDIO_TARGETS = [
    ('dev', 'Development branch (review via pull request)'),
    ('stage', 'Staging (merged automatically)'),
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
    lts_studio_github_issue_url = fields.Char(
        string='GitHub Issue',
        readonly=True,
        copy=False,
        help='Issue created when the request was handed over to the agent.',
    )
    lts_studio_target = fields.Selection(
        selection=LTS_STUDIO_TARGETS,
        string='Target',
        default='dev',
        required=True,
        tracking=True,
        copy=False,
        help='Development: the agent works on its own branch and opens a pull request for review. '
             'Staging: the pull request is merged into stage automatically. Production is never a target.',
    )

    def _lts_studio_check_reviewer(self, vals_list):
        """Only reviewers may approve, reject or hand over. The check uses the logged-in user, also under sudo()."""
        if any(vals.get('lts_studio_state') in LTS_STUDIO_REVIEW_STATES for vals in vals_list) \
                and not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve, reject or hand over a request.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._lts_studio_check_reviewer(vals_list)
        tasks = super().create(vals_list)
        tasks.filtered('lts_studio_request')._lts_studio_sync_stage()
        return tasks

    def write(self, vals):
        self._lts_studio_check_reviewer([vals])
        result = super().write(vals)
        if 'lts_studio_state' in vals or 'lts_studio_request' in vals or 'project_id' in vals:
            self.filtered('lts_studio_request')._lts_studio_sync_stage()
        return result

    def _lts_studio_sync_stage(self):
        """Move requests to the project stage mapped to their Latus Studio status (one way: status -> stage).

        Stages without a mapped status are never used; without a matching stage the task stays where it is.
        """
        for task in self:
            stage = task.project_id.type_ids.filtered(lambda s: s.lts_studio_state == task.lts_studio_state)[:1]
            if stage and task.stage_id != stage:
                task.stage_id = stage

    # ------------------------------------------------------------------
    # Hand-over to the Claude agent (GitHub issue + "@claude" comment)
    # ------------------------------------------------------------------

    @staticmethod
    def _lts_studio_github_headers(token):
        return {
            'Authorization': f'Bearer {token}',
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28',
        }

    def _lts_studio_github_token(self):
        return (self.env['ir.config_parameter'].sudo().get_str(LTS_STUDIO_TOKEN_PARAM) or '').strip()

    def _lts_studio_github_post(self, token, path, payload):
        response = requests.post(
            f'{LTS_STUDIO_GITHUB_API}{path}',
            json=payload,
            headers=self._lts_studio_github_headers(token),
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
            f'Anfrage aus Latus Studio (Odoo-Aufgabe {self.id}, Projekt «{self.project_id.name}», '
            f'Ziel: {self.lts_studio_target}).\n\n'
            f'## Beschreibung\n\n{description}\n\n'
            f'---\nOdoo: {link}\n'
        )

    def _lts_studio_review(self, state):
        """Approve or reject submitted requests. The reviewer check in write() applies as well."""
        if not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve, reject or hand over a request.'))
        if any(not task.lts_studio_request or task.lts_studio_state not in ('submitted', 'in_review') for task in self):
            raise UserError(_('Only submitted requests can be approved or rejected.'))
        self.write({'lts_studio_state': state})
        return True

    def action_lts_studio_approve(self):
        return self._lts_studio_review('approved')

    def action_lts_studio_reject(self):
        return self._lts_studio_review('rejected')

    def action_lts_studio_open_handover(self):
        """Ask the reviewer for the target before handing the request over to the agent."""
        self.ensure_one()
        if not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve, reject or hand over a request.'))
        if not self.lts_studio_request or self.lts_studio_state != 'approved':
            raise UserError(_('Only approved requests can be handed over to the agent.'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Hand over to agent'),
            'res_model': 'lts.studio.handover',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_task_id': self.id, 'default_target': self.lts_studio_target},
        }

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
        token = self._lts_studio_github_token()
        if not token:
            raise UserError(_('The GitHub token is missing (system parameter %s).', LTS_STUDIO_TOKEN_PARAM))

        issue = self._lts_studio_github_post(token, f'/repos/{repo}/issues', {
            'title': self.name,
            'body': self._lts_studio_issue_body(),
        })
        self._lts_studio_github_post(token, f'/repos/{repo}/issues/{issue["number"]}/comments', {
            # The workflow reads the target from this comment (written with Latus' token, never by customers).
            'body': f'{LTS_STUDIO_AGENT_COMMENT}\n\nlts-target: {self.lts_studio_target}',
        })
        self.write({
            'lts_studio_github_issue_url': issue['html_url'],
            'lts_studio_state': 'in_progress',
        })
        self.message_post(body=Markup('%s <a href="%s" target="_blank">%s</a>') % (
            _('Handed over to the agent:'), issue['html_url'], issue['html_url']))
        return True

    # ------------------------------------------------------------------
    # Feedback from GitHub: issue closed as completed (merged PR with "Closes #N") -> Done
    # ------------------------------------------------------------------

    def _lts_studio_sync_github(self):
        """Set requests in progress to Done when their GitHub issue was closed as completed.

        Errors are logged per request and never stop the others (the method also runs from a cron).
        """
        token = self._lts_studio_github_token()
        if not token:
            _logger.warning('Latus Studio: GitHub token missing, skipping sync.')
            return
        for task in self.filtered(lambda t: t.lts_studio_state == 'in_progress' and t.lts_studio_github_issue_url):
            match = LTS_STUDIO_ISSUE_URL_RE.match(task.lts_studio_github_issue_url)
            if not match:
                continue
            try:
                response = requests.get(
                    f'{LTS_STUDIO_GITHUB_API}/repos/{match["repo"]}/issues/{match["number"]}',
                    headers=self._lts_studio_github_headers(token),
                    timeout=30,
                )
            except requests.RequestException as error:
                _logger.warning('Latus Studio: GitHub sync failed for task %s: %s', task.id, error)
                continue
            if response.status_code != 200:
                _logger.warning('Latus Studio: GitHub sync for task %s returned %s', task.id, response.status_code)
                continue
            issue = response.json()
            if issue.get('state') == 'closed' and issue.get('state_reason') == 'completed':
                task.lts_studio_state = 'done'
                task.message_post(body=_('Implemented: the GitHub issue was closed as completed.'))

    @api.model
    def _cron_lts_studio_sync_github(self):
        self.search([('lts_studio_state', '=', 'in_progress'),
                     ('lts_studio_github_issue_url', '!=', False)])._lts_studio_sync_github()

    def action_lts_studio_check_github(self):
        if not self.env.user.has_group('lts_studio.group_lts_studio_reviewer'):
            raise UserError(_('Only Latus Studio reviewers can approve, reject or hand over a request.'))
        if not self._lts_studio_github_token():
            raise UserError(_('The GitHub token is missing (system parameter %s).', LTS_STUDIO_TOKEN_PARAM))
        self._lts_studio_sync_github()
        if all(task.lts_studio_state == 'done' for task in self):
            return True
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'message': _('The GitHub issue is not closed as completed yet.'),
                'type': 'info',
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }
