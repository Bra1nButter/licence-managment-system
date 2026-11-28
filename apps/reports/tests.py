import io
import openpyxl
from django.core.management import call_command
from django.test import Client, TestCase
from apps.core.models import LifecycleLog
from apps.licenses.models import License, SoftwareRequest


class ReportsAndDashboardTests(TestCase):
    def setUp(self):
        call_command("seed_demo_data")
        self.client = Client()

    def test_anonymous_redirect_and_healthcheck(self):
        health = self.client.get("/health/")
        self.assertEqual(health.status_code, 200)

        for url in ["/", "/licenses/", "/installations/", "/requests/", "/reports/economics/", "/reports/audit/"]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 302, f"Expected redirect for anonymous {url}")
            self.assertIn("/accounts/login/", resp["Location"])

    def test_sam_manager_full_access_and_exports(self):
        self.assertTrue(self.client.login(username="sam_engineer", password="softcycle123"))

        for url in ["/", "/licenses/", "/installations/", "/requests/", "/reports/economics/", "/reports/audit/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Failed URL: {url}")

        xlsx_res = self.client.get("/reports/export/compliance.xlsx")
        self.assertEqual(xlsx_res.status_code, 200)
        wb = openpyxl.load_workbook(io.BytesIO(xlsx_res.content))
        self.assertIn("Реестр лицензий", wb.sheetnames)
        self.assertIn("Инсталляции и Compliance", wb.sheetnames)

        pdf_res = self.client.get("/reports/export/commissioning-act.pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))

    def test_rbac_enforcement_for_employee_and_finance(self):
        # 1. Сотрудник (EMPLOYEE)
        self.assertTrue(self.client.login(username="employee_cad", password="softcycle123"))
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/requests/").status_code, 200)
        for forbidden_url in [
            "/licenses/",
            "/installations/",
            "/reports/economics/",
            "/reports/audit/",
            "/reports/export/compliance.xlsx",
            "/reports/export/commissioning-act.pdf",
        ]:
            self.assertEqual(self.client.get(forbidden_url).status_code, 403, f"Expected 403 for {forbidden_url}")
        self.assertEqual(self.client.post("/installations/reharvest/").status_code, 403)

        # 2. Финансовый аналитик (FINANCE_MANAGER)
        self.assertTrue(self.client.login(username="finance_director", password="softcycle123"))
        self.assertEqual(self.client.get("/reports/economics/").status_code, 200)
        self.assertEqual(self.client.get("/reports/audit/").status_code, 200)
        self.assertEqual(self.client.post("/installations/reharvest/").status_code, 403)

        lic = License.objects.first()
        self.assertEqual(
            self.client.post(f"/licenses/{lic.pk}/transition/", {"new_stage": "RETIRED"}).status_code,
            403,
        )

        new_req = SoftwareRequest.objects.filter(status=SoftwareRequest.Status.NEW).first()
        approve_res = self.client.post(f"/requests/{new_req.pk}/action/", {"action": "approve"})
        self.assertEqual(approve_res.status_code, 302)
        new_req.refresh_from_db()
        self.assertEqual(new_req.status, SoftwareRequest.Status.APPROVED)
        self.assertEqual(new_req.reviewed_by.personnel_number, "ТАБ-002")

        # Финансист не может технически выдавать лицензию по заявке
        fulfill_forbidden = self.client.post(
            f"/requests/{new_req.pk}/action/",
            {"action": "fulfill", "license_id": lic.pk},
        )
        self.assertEqual(fulfill_forbidden.status_code, 403)

    def test_sam_audit_actor_and_request_fulfill_via_ui(self):
        self.assertTrue(self.client.login(username="sam_engineer", password="softcycle123"))
        new_req = SoftwareRequest.objects.filter(status=SoftwareRequest.Status.NEW).first()
        lic = License.objects.filter(software_product=new_req.software_product).first()

        res = self.client.post(
            f"/requests/{new_req.pk}/action/",
            {"action": "fulfill", "license_id": lic.pk},
        )
        self.assertEqual(res.status_code, 302)
        new_req.refresh_from_db()
        self.assertEqual(new_req.status, SoftwareRequest.Status.FULFILLED)

        last_log = LifecycleLog.objects.filter(entity_type="SoftwareRequest", entity_id=new_req.pk).first()
        self.assertIsNotNone(last_log)
        self.assertIsNotNone(last_log.actor)
        self.assertEqual(last_log.actor.personnel_number, "ТАБ-001")

    def test_economics_ru_locale_number_input_and_edge_cases(self):
        self.assertTrue(self.client.login(username="finance_director", password="softcycle123"))
        res = self.client.get("/reports/economics/")
        self.assertEqual(res.status_code, 200)
        html = res.content.decode("utf-8")
        # В HTML5 input[type=number] значение должно быть с точкой, даже при LANGUAGE_CODE='ru-ru'
        self.assertIn('value="1.5"', html)
        self.assertNotIn('value="1,5"', html)

        # Невалидные параметры не должны вызывать 500 ошибку
        res_bad = self.client.get("/reports/economics/?r1=abc&r2=-100&n=xyz")
        self.assertEqual(res_bad.status_code, 200)

        # Нулевая/отрицательная экономия должна отображать отсутствие окупаемости
        res_no_payback = self.client.get("/reports/economics/?r1=800000&r2=900000&n=1.5")
        self.assertEqual(res_no_payback.status_code, 200)
        self.assertIn("Не окупается", res_no_payback.content.decode("utf-8"))