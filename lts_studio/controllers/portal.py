# -*- coding: utf-8 -*-
from werkzeug.exceptions import NotFound

from odoo import Command, _, http
from odoo.http import request
from odoo.tools import plaintext2html
from odoo.addons.portal.controllers.portal import CustomerPortal


class LtsStudioPortal(CustomerPortal):
    """Latus Studio pages in the customer portal.

    Portal users have no rights on project.task, so all access goes through sudo() and is always limited to
    the requests of the user's own company (commercial partner).
    """

    def _lts_studio_company(self):
        return request.env.user.partner_id.commercial_partner_id

    def _lts_studio_requests_domain(self):
        return [
            ('lts_studio_request', '=', True),
            ('partner_id', 'child_of', self._lts_studio_company().id),
        ]

    def _lts_studio_projects(self):
        """Projects in which the user's company may file requests."""
        return request.env['project.project'].sudo().search([
            ('partner_id', 'child_of', self._lts_studio_company().id),
        ])

    def _lts_studio_get_request(self, request_id):
        task_sudo = request.env['project.task'].sudo().search(
            [('id', '=', request_id)] + self._lts_studio_requests_domain(), limit=1)
        if not task_sudo:
            raise NotFound()
        return task_sudo

    def _lts_studio_render(self, selected=None, **values):
        requests_sudo = request.env['project.task'].sudo().search(
            self._lts_studio_requests_domain(), order='create_date desc, id desc')
        if selected is None:
            selected = requests_sudo[:1]
        values.setdefault('form_values', {})
        values.update({
            'page_name': 'lts_studio',
            'lts_requests': requests_sudo,
            'lts_selected': selected,
            'lts_projects': self._lts_studio_projects(),
            'lts_target_choice': any(self._lts_studio_projects().mapped('lts_studio_portal_target')),
        })
        return request.render('lts_studio.portal_my_studio', values)

    @http.route('/my/studio', type='http', auth='user', website=True)
    def lts_studio_home(self, **kw):
        return self._lts_studio_render()

    @http.route('/my/studio/<int:request_id>', type='http', auth='user', website=True)
    def lts_studio_request(self, request_id, **kw):
        return self._lts_studio_render(selected=self._lts_studio_get_request(request_id))

    @http.route('/my/studio/new', type='http', auth='user', website=True, methods=['GET', 'POST'])
    def lts_studio_new(self, **post):
        if request.httprequest.method == 'GET':
            return self._lts_studio_render(show_form=True)

        title = (post.get('title') or '').strip()[:100]
        description = (post.get('description') or '').strip()[:2000]
        projects = self._lts_studio_projects()
        project = projects.filtered(lambda p: str(p.id) == post.get('project_id')) if len(projects) > 1 else projects
        if not title or not description or not project:
            return self._lts_studio_render(
                show_form=True,
                form_values=post,
                error=_('Please fill in all fields.') if projects else _('No project is set up for your company yet.'),
            )

        # The customer may only pre-select the target if Latus allows it on the project; prod is never possible.
        target = post.get('target') if project.lts_studio_portal_target and post.get('target') in ('dev', 'stage') \
            else 'dev'
        task_sudo = request.env['project.task'].sudo().create({
            'name': title,
            'lts_studio_target': target,
            'description': plaintext2html(description),
            'project_id': project.id,
            'partner_id': request.env.user.partner_id.id,
            'lts_studio_request': True,
            'lts_studio_state': 'draft',
            # Never assign the portal user (customer) to the internal task: use the project manager, if any.
            'user_ids': [Command.set(project.user_id.ids)],
        })
        return request.redirect(f'/my/studio/{task_sudo.id}')

    @http.route('/my/studio/<int:request_id>/submit', type='http', auth='user', website=True, methods=['POST'])
    def lts_studio_submit(self, request_id, **post):
        task_sudo = self._lts_studio_get_request(request_id)
        if task_sudo.lts_studio_state == 'draft':
            # sudo() keeps the portal user as author of the tracking message in the chatter.
            task_sudo.lts_studio_state = 'submitted'
        return request.redirect(f'/my/studio/{task_sudo.id}')
