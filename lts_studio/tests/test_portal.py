# -*- coding: utf-8 -*-
from odoo.tests import HttpCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestLtsStudioPortal(HttpCase):
    """Portal users only see and change Latus Studio requests of their own company."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.company_a = Partner.create({'name': 'Customer A', 'is_company': True})
        cls.company_b = Partner.create({'name': 'Customer B', 'is_company': True})
        cls.user_a = new_test_user(cls.env, login='lts_studio_portal_a', groups='base.group_portal')
        cls.user_a.partner_id.parent_id = cls.company_a
        cls.user_b = new_test_user(cls.env, login='lts_studio_portal_b', groups='base.group_portal')
        cls.user_b.partner_id.parent_id = cls.company_b
        cls.project_a = cls.env['project.project'].create({'name': 'Project A', 'partner_id': cls.company_a.id})
        cls.project_b = cls.env['project.project'].create({'name': 'Project B', 'partner_id': cls.company_b.id})
        cls.request_b = cls.env['project.task'].create({
            'name': 'Secret request of B',
            'project_id': cls.project_b.id,
            'partner_id': cls.user_b.partner_id.id,
            'lts_studio_request': True,
        })

    def test_portal_card(self):
        card = self.env.ref('lts_studio.portal_entry_lts_studio')
        self.assertEqual(card.url, '/my/studio')
        self.assertTrue(card.is_config_card)

    def test_list_shows_only_own_company(self):
        self.authenticate(self.user_a.login, self.user_a.login)
        response = self.url_open('/my/studio')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('Secret request of B', response.text)

    def test_request_of_other_company_not_found(self):
        self.authenticate(self.user_a.login, self.user_a.login)
        response = self.url_open(f'/my/studio/{self.request_b.id}')
        self.assertEqual(response.status_code, 404)

    def test_cannot_submit_request_of_other_company(self):
        self.authenticate(self.user_a.login, self.user_a.login)
        response = self.url_open(f'/my/studio/{self.request_b.id}/submit', data={'csrf_token': self.csrf_token()})
        self.assertEqual(response.status_code, 404)
        self.env.invalidate_all()
        self.assertEqual(self.request_b.lts_studio_state, 'draft')

    def test_new_request_form_has_all_fields(self):
        self.authenticate(self.user_a.login, self.user_a.login)
        response = self.url_open('/my/studio/new')
        self.assertEqual(response.status_code, 200)
        self.assertIn('name="title"', response.text)
        self.assertIn('<textarea', response.text)
        self.assertIn('name="description"', response.text)

    def test_create_and_submit_request(self):
        self.authenticate(self.user_a.login, self.user_a.login)
        response = self.url_open('/my/studio/new', data={
            'csrf_token': self.csrf_token(),
            'title': 'Budget alert',
            'description': 'Warn us when a project reaches its budget.',
        })
        self.assertEqual(response.status_code, 200)
        task = self.env['project.task'].search([('name', '=', 'Budget alert')])
        self.assertEqual(len(task), 1)
        self.assertTrue(task.lts_studio_request)
        self.assertEqual(task.lts_studio_state, 'draft')
        self.assertEqual(task.project_id, self.project_a)
        self.assertEqual(task.partner_id, self.user_a.partner_id)
        self.assertNotIn(self.user_a, task.user_ids, 'The customer must never be assigned to the internal task.')
        self.assertEqual(task.user_ids, self.project_a.user_id)

        self.url_open(f'/my/studio/{task.id}/submit', data={'csrf_token': self.csrf_token()})
        self.env.invalidate_all()
        self.assertEqual(task.lts_studio_state, 'submitted')

    def _create_with_target(self, title, target):
        self.authenticate(self.user_a.login, self.user_a.login)
        self.url_open('/my/studio/new', data={
            'csrf_token': self.csrf_token(), 'title': title, 'description': 'Test', 'target': target,
        })
        return self.env['project.task'].search([('name', '=', title)])

    def test_target_choice_only_if_project_allows_it(self):
        self.assertFalse(self.project_a.lts_studio_portal_target)
        task = self._create_with_target('Target not allowed', 'stage')
        self.assertEqual(task.lts_studio_target, 'dev', 'Without the project setting the choice is ignored.')

        self.project_a.lts_studio_portal_target = True
        self.env.flush_all()
        page = self.url_open('/my/studio/new')
        self.assertIn('name="target"', page.text)
        task = self._create_with_target('Target allowed', 'stage')
        self.assertEqual(task.lts_studio_target, 'stage')
        task = self._create_with_target('Target prod', 'prod')
        self.assertEqual(task.lts_studio_target, 'dev', 'Production can never be chosen.')
