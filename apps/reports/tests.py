from django.core.management import call_command
from django.test import Client, TestCase


class ReportsAndDashboardTests(TestCase):
    def setUp(self):
        call_command("seed_demo_data")
        self.client = Client()

    def test_all_pages_return_200(self):
        for url in ["/", "/licenses/", "/installations/", "/requests/", "/reports/economics/", "/reports/audit/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"Failed URL: {url}")

    def test_excel_and_pdf_exports(self):
        xlsx_res = self.client.get("/reports/export/compliance.xlsx")
        self.assertEqual(xlsx_res.status_code, 200)
        self.assertTrue(len(xlsx_res.content) > 500)

        pdf_res = self.client.get("/reports/export/commissioning-act.pdf")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))