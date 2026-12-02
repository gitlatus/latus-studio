# -*- coding: utf-8 -*-
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestLtsStudioReviewRights(TransactionCase):
    """Only members of the reviewer group can approve or reject a Latus Studio request."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project_user = new_test_user(
            cls.env, login='lts_studio_project_user', groups='project.group_project_manager')
        cls.reviewer = new_test_user(
            cls.env, login='lts_studio_reviewer',
            groups='project.group_project_user,lts_studio.group_lts_studio_reviewer')
        cls.project = cls.env['project.project'].create({'name': 'Review project'})

    def _new_request(self, user):
        return self.env['project.task'].with_user(user).create({
            'name': 'Request', 'project_id': self.project.id, 'lts_studio_request': True,
        })

    def test_user_without_group_cannot_approve_or_reject(self):
        task = self._new_request(self.project_user)
        for state in ('approved', 'rejected'):
            with self.subTest(state=state):
                with self.assertRaises(UserError):
                    task.write({'lts_studio_state': state})
                with self.assertRaises(UserError):
                    task.sudo().write({'lts_studio_state': state})
                with self.assertRaises(UserError):
                    self.env['project.task'].with_user(self.project_user).create({
                        'name': 'Direct', 'project_id': self.project.id, 'lts_studio_state': state,
                    })
        self.assertEqual(task.lts_studio_state, 'draft')

    def test_approve_and_reject_buttons(self):
        approved = self._new_request(self.reviewer)
        approved.write({'lts_studio_state': 'submitted'})
        approved.action_lts_studio_approve()
        self.assertEqual(approved.lts_studio_state, 'approved')

        rejected = self._new_request(self.reviewer)
        rejected.write({'lts_studio_state': 'in_review'})
        rejected.action_lts_studio_reject()
        self.assertEqual(rejected.lts_studio_state, 'rejected')

        draft = self._new_request(self.reviewer)
        with self.assertRaises(UserError):
            draft.action_lts_studio_approve()

        submitted = self._new_request(self.project_user)
        submitted.write({'lts_studio_state': 'submitted'})
        for action in ('action_lts_studio_approve', 'action_lts_studio_reject'):
            with self.subTest(action=action), self.assertRaises(UserError):
                getattr(submitted, action)()
        self.assertEqual(submitted.lts_studio_state, 'submitted')

    def test_reviewer_can_approve_and_reject(self):
        task = self._new_request(self.reviewer)
        task.write({'lts_studio_state': 'approved'})
        self.assertEqual(task.lts_studio_state, 'approved')
        task.write({'lts_studio_state': 'rejected'})
        self.assertEqual(task.lts_studio_state, 'rejected')

    def test_user_without_group_can_submit_and_review(self):
        task = self._new_request(self.project_user)
        task.write({'lts_studio_state': 'submitted'})
        self.assertEqual(task.lts_studio_state, 'submitted')
        task.sudo().write({'lts_studio_state': 'in_review'})
        self.assertEqual(task.lts_studio_state, 'in_review')
