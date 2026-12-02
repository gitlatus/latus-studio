# -*- coding: utf-8 -*-
from unittest.mock import MagicMock, patch

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

POST = 'odoo.addons.lts_studio.models.project_task.requests.post'


def _response(status, payload):
    response = MagicMock(status_code=status)
    response.json.return_value = payload
    return response


@tagged('post_install', '-at_install')
class TestLtsStudioAgentHandover(TransactionCase):
    """Approved requests are handed over to the agent as a GitHub issue with an "@claude" comment."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('lts_studio.github_token', 'test-token')
        cls.reviewer = new_test_user(
            cls.env, login='lts_studio_handover_reviewer',
            groups='project.group_project_user,lts_studio.group_lts_studio_reviewer')
        cls.project_user = new_test_user(
            cls.env, login='lts_studio_handover_user', groups='project.group_project_manager')
        cls.project = cls.env['project.project'].create({
            'name': 'Handover project', 'lts_studio_github_repo': 'gitlatus/latus-studio'})
        cls.task = cls.env['project.task'].with_user(cls.reviewer).create({
            'name': 'Budget alert', 'project_id': cls.project.id, 'lts_studio_request': True,
            'description': '<p>Warn us early.</p>', 'lts_studio_state': 'approved',
        })

    def test_handover_creates_issue_and_comment(self):
        issue = {'number': 7, 'html_url': 'https://github.com/gitlatus/latus-studio/issues/7'}
        with patch(POST, side_effect=[_response(201, issue), _response(201, {'id': 1})]) as post:
            self.task.with_user(self.reviewer).action_lts_studio_send_to_agent()

        self.assertEqual(post.call_count, 2)
        issue_call, comment_call = post.call_args_list
        self.assertEqual(issue_call.args[0], 'https://api.github.com/repos/gitlatus/latus-studio/issues')
        self.assertEqual(issue_call.kwargs['json']['title'], 'Budget alert')
        self.assertIn('Warn us early.', issue_call.kwargs['json']['body'])
        self.assertEqual(issue_call.kwargs['headers']['Authorization'], 'Bearer test-token')
        self.assertEqual(comment_call.args[0],
                         'https://api.github.com/repos/gitlatus/latus-studio/issues/7/comments')
        self.assertEqual(comment_call.kwargs['json']['body'], '@claude Bitte umsetzen.\n\nlts-target: dev')
        self.assertEqual(self.task.lts_studio_state, 'in_progress')
        self.assertEqual(self.task.lts_studio_github_issue_url, issue['html_url'])

    def test_dialog_sets_target_and_hands_over(self):
        action = self.task.with_user(self.reviewer).action_lts_studio_open_handover()
        self.assertEqual(action['res_model'], 'lts.studio.handover')
        self.assertEqual(action['context']['default_target'], 'dev')
        dialog = self.env['lts.studio.handover'].with_user(self.reviewer).create({
            'task_id': self.task.id, 'target': 'stage'})
        issue = {'number': 8, 'html_url': 'https://github.com/gitlatus/latus-studio/issues/8'}
        with patch(POST, side_effect=[_response(201, issue), _response(201, {'id': 1})]) as post:
            dialog.action_confirm()
        self.assertEqual(self.task.lts_studio_target, 'stage')
        self.assertIn('lts-target: stage', post.call_args_list[1].kwargs['json']['body'])
        self.assertEqual(self.task.lts_studio_state, 'in_progress')

    def test_dialog_only_for_reviewers_and_approved_requests(self):
        with self.assertRaises(UserError):
            self.task.with_user(self.project_user).action_lts_studio_open_handover()
        self.task.lts_studio_state = 'submitted'
        with self.assertRaises(UserError):
            self.task.with_user(self.reviewer).action_lts_studio_open_handover()

    def test_only_reviewers_can_hand_over(self):
        with patch(POST) as post, self.assertRaises(UserError):
            self.task.with_user(self.project_user).action_lts_studio_send_to_agent()
        post.assert_not_called()

    def test_only_approved_requests(self):
        self.task.lts_studio_state = 'submitted'
        with patch(POST) as post, self.assertRaises(UserError):
            self.task.with_user(self.reviewer).action_lts_studio_send_to_agent()
        post.assert_not_called()

    def test_missing_repository_or_token(self):
        self.project.lts_studio_github_repo = False
        with patch(POST) as post, self.assertRaises(UserError):
            self.task.with_user(self.reviewer).action_lts_studio_send_to_agent()
        post.assert_not_called()
        self.project.lts_studio_github_repo = 'gitlatus/latus-studio'
        self.env['ir.config_parameter'].sudo().set_str('lts_studio.github_token', False)
        with patch(POST) as post, self.assertRaises(UserError):
            self.task.with_user(self.reviewer).action_lts_studio_send_to_agent()
        post.assert_not_called()

    def test_github_error_keeps_request_approved(self):
        with patch(POST, return_value=_response(403, {'message': 'Resource not accessible'})), \
                self.assertRaises(UserError):
            self.task.with_user(self.reviewer).action_lts_studio_send_to_agent()
        self.assertEqual(self.task.lts_studio_state, 'approved')
        self.assertFalse(self.task.lts_studio_github_issue_url)

    def test_in_progress_only_for_reviewers(self):
        with self.assertRaises(UserError):
            self.task.with_user(self.project_user).write({'lts_studio_state': 'in_progress'})
