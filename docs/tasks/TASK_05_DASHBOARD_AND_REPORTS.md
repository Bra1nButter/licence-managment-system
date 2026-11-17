# ✅ TASK 05: Веб-интерфейс, аналитический дашборд, отчеты (Excel/PDF), экономика и демо-данные (`apps.reports`)

- **Статус:** ✅ **ВЫПОЛНЕНО**
- **Модуль:** `apps/reports/`, `templates/reports/`, `apps/core/management/commands/seed_demo_data.py`

## Цель задачи
Создать пользовательский веб-интерфейс (Bootstrap 5 + Chart.js), генераторы отчетов в Excel/PDF, интерактивный расчет экономического эффекта по п. 3.6 методички и команду `seed_demo_data`.

## Definition of Done (Критерии приемки)
- [x] Реализована команда `python manage.py seed_demo_data`.
- [x] Реализованы страницы: Дашборд (`/`), Реестр лицензий (`/licenses/`), Инсталляции (`/installations/`), Заявки (`/requests/`), Экономический эффект (`/reports/economics/`), Аудит (`/reports/audit/`).
- [x] Реализована выгрузка Excel (`/reports/export/compliance.xlsx`) и PDF-акта с поддержкой кириллицы (`/reports/export/commissioning-act.pdf`).
- [x] Написаны интеграционные тесты в `apps/reports/tests.py`.

<details>
<summary><b>📄 Отчет о выполнении (Implementation Log)</b></summary>

- В `apps/reports/services.py` реализованы `get_dashboard_metrics`, `calculate_economic_effect` (Таблицы 3.3, 3.4, 3.5 и формула `E = (R1 - R2) * N - S`), `generate_compliance_excel` и `generate_commissioning_pdf`.
- В `Dockerfile` добавлен пакет `fonts-dejavu-core` для корректного отображения кириллицы в PDF-актах.
</details>