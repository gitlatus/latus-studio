# -*- coding: utf-8 -*-
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestLtsStudioStageSync(TransactionCase):
    """Requests follow the project stage mapped to their Latus Studio status (status -> stage only)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.reviewer = new_test_user(
            cls.env, login='lts_studio_stage_reviewer',
            groups='project.group_project_user,lts_studio.group_lts_studio_reviewer')
        Stage = cls.env['project.task.type']
        cls.stage_new = Stage.create({'name': 'New', 'sequence': 1, 'lts_studio_state': 'submitted'})
        cls.stage_work = Stage.create({'name': 'In Progress', 'sequence': 2, 'lts_studio_state': 'in_progress'})
        cls.stage_done = Stage.create({'name': 'Done', 'sequence': 3, 'lts_studio_state': 'done'})
        cls.stage_free = Stage.create({'name': 'Waiting', 'sequence': 4})
        cls.project = cls.env['project.project'].create({
            'name': 'Stage project',
            'type_ids': [(6, 0, (cls.stage_new | cls.stage_work | cls.stage_done | cls.stage_free).ids)],
        })

    def _request(self, **vals):
        return self.env['project.task'].with_user(self.reviewer).create({
            'name': 'Request', 'project_id': self.project.id, 'lts_studio_request': True, **vals})

    def test_status_moves_request_to_mapped_stage(self):
        task = self._request(lts_studio_state='submitted')
        self.assertEqual(task.stage_id, self.stage_new)
        task.lts_studio_state = 'in_progress'
        self.assertEqual(task.stage_id, self.stage_work)
        task.lts_studio_state = 'done'
        self.assertEqual(task.stage_id, self.stage_done)

    def test_status_without_mapped_stage_keeps_stage(self):
        task = self._request(lts_studio_state='submitted')
        task.stage_id = self.stage_free
        task.lts_studio_state = 'in_review'
        self.assertEqual(task.stage_id, self.stage_free)

    def test_moving_the_stage_does_not_change_the_status(self):
        task = self._request(lts_studio_state='submitted')
        task.stage_id = self.stage_done
        self.assertEqual(task.lts_studio_state, 'submitted')

    def test_normal_tasks_are_not_moved(self):
        task = self.env['project.task'].create({
            'name': 'Normal task', 'project_id': self.project.id, 'stage_id': self.stage_free.id})
        task.lts_studio_state = 'done'
        self.assertEqual(task.stage_id, self.stage_free)
