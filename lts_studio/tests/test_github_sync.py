# -*- coding: utf-8 -*-
from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

GET = 'odoo.addons.lts_studio.models.project_task.requests.get'
ISSUE_URL = 'https://github.com/gitlatus/latus-studio/issues/7'


def _response(status, payload):
    response = MagicMock(status_code=status)
    response.json.return_value = payload
    return response


@tagged('post_install', '-at_install')
class TestLtsStudioGithubSync(TransactionCase):
    """Requests in progress become Done when their GitHub issue is closed as completed."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('lts_studio.github_token', 'test-token')
        cls.reviewer = new_test_user(
            cls.env, login='lts_studio_sync_reviewer',
            groups='project.group_project_user,lts_studio.group_lts_studio_reviewer')
        cls.project_user = new_test_user(
            cls.env, login='lts_studio_sync_user', groups='project.group_project_manager')
        cls.project = cls.env['project.project'].create({'name': 'Sync project'})
        cls.task = cls.env['project.task'].with_user(cls.reviewer).create({
            'name': 'Budget alert', 'project_id': cls.project.id, 'lts_studio_request': True,
            'lts_studio_state': 'in_progress', 'lts_studio_github_issue_url': ISSUE_URL,
        })

    def test_closed_as_completed_sets_done(self):
        with patch(GET, return_value=_response(200, {'state': 'closed', 'state_reason': 'completed'})) as get:
            self.env['project.task']._cron_lts_studio_sync_github()
        self.assertEqual(get.call_args.args[0], 'https://api.github.com/repos/gitlatus/latus-studio/issues/7')
        self.assertEqual(get.call_args.kwargs['headers']['Authorization'], 'Bearer test-token')
        self.assertEqual(self.task.lts_studio_state, 'done')

    def test_open_or_not_planned_stays_in_progress(self):
        for payload in ({'state': 'open', 'state_reason': None},
                        {'state': 'closed', 'state_reason': 'not_planned'}):
            with self.subTest(payload=payload), patch(GET, return_value=_response(200, payload)):
                self.env['project.task']._cron_lts_studio_sync_github()
                self.assertEqual(self.task.lts_studio_state, 'in_progress')

    def test_github_errors_do_not_stop_the_cron(self):
        with patch(GET, return_value=_response(404, {'message': 'Not Found'})):
            self.env['project.task']._cron_lts_studio_sync_github()
        with patch(GET, side_effect=requests.ConnectionError('offline')):
            self.env['project.task']._cron_lts_studio_sync_github()
        self.assertEqual(self.task.lts_studio_state, 'in_progress')

    def test_without_token_nothing_is_called(self):
        self.env['ir.config_parameter'].sudo().set_str('lts_studio.github_token', False)
        with patch(GET) as get:
            self.env['project.task']._cron_lts_studio_sync_github()
        get.assert_not_called()

    def test_check_button_only_for_reviewers(self):
        with patch(GET) as get, self.assertRaises(UserError):
            self.task.with_user(self.project_user).action_lts_studio_check_github()
        get.assert_not_called()
        with patch(GET, return_value=_response(200, {'state': 'closed', 'state_reason': 'completed'})):
            self.task.with_user(self.reviewer).action_lts_studio_check_github()
        self.assertEqual(self.task.lts_studio_state, 'done')

    def test_done_only_for_reviewers(self):
        with self.assertRaises(UserError):
            self.task.with_user(self.project_user).write({'lts_studio_state': 'done'})
