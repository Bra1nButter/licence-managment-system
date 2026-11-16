# Информационное обеспечение и схема базы данных (п. 3.3 ТЗ)

В соответствии с требованиями методических указаний (п. 3.3), сущности информационной системы разделены на **материальные** и **информационные**, а также классифицированы по видам информации: **справочная**, **условно-постоянная** и **оперативная**.

---

## 1. Классификация сущностей

### 1.1. Материальные сущности
Отражают физические объекты и персонал предприятия:
1. **Сотрудник (`Employee`)** — штатный работник предприятия, за которым закрепляются рабочие станции и именные лицензии.
2. **Рабочая станция / Сервер (`Workstation`)** — физическая или виртуальная вычислительная единица, на которую устанавливается ПО.

### 1.2. Информационные сущности

#### А) Справочная информация (редко изменяемые классификаторы)
1. **Подразделение (`Department`)** — отделы и департаменты предприятия.
2. **Вендор / Правообладатель (`Vendor`)** — разработчик или поставщик ПО.
3. **Категория ПО (`SoftwareCategory`)** — функциональный класс ПО (ОС, СУБД, САПР, Офисное ПО, СЗИ и др.).
4. **Тип лицензирования (`LicenseType`)** — схема лицензирования (Perpetual/Бессрочная, Subscription/Подписка, Concurrent/Плавающая, OEM, OpenSource).

#### Б) Условно-постоянная информация (каталоги и нормативно-договорная база)
1. **Программный продукт (`SoftwareProduct`)** — карточка конкретного ПО и версии в каталоге предприятия.
2. **Договор поставки (`Contract`)** — юридический и финансовый документ закупки или продления прав на ПО.

#### В) Оперативная информация (динамически изменяемые учетные записи)
1. **Лицензия (`License`)** — конкретный экземпляр/пул прав на использование ПО с ключом, квотой, сроками и текущим этапом ЖЦ.
2. **Установка ПО (`Installation`)** — факт инсталляции ПО на конкретную рабочую станцию с привязкой к лицензии (или без нее — при обнаружении нелицензионной копии).
3. **Заявка на ПО (`SoftwareRequest`)** — запрос сотрудника на выделение лицензии или закупку.
4. **Журнал событий ЖЦ (`LifecycleLog`)** — хронологическая запись о смене этапа жизненного цикла лицензии или статуса актива.

---

## 2. Спецификация таблиц и полей БД

### 2.1. Модуль `apps.core`

#### Таблица `core_department` (Подразделения)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `code` | CharField(20) | UNIQUE, NOT NULL | Код подразделения (напр., `IT-01`) |
| `name` | CharField(150) | NOT NULL | Наименование подразделения |
| `manager_name` | CharField(150) | BLANK | ФИО руководителя подразделения |

#### Таблица `core_employee` (Сотрудники)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `user` | OneToOne(User) | NULL, BLANK | Связь с учетной записью Django |
| `personnel_number` | CharField(30) | UNIQUE, NOT NULL | Табельный номер |
| `full_name` | CharField(200) | NOT NULL | ФИО сотрудника |
| `email` | EmailField | NOT NULL | Корпоративный email |
| `position` | CharField(150) | NOT NULL | Должность |
| `department` | ForeignKey(`Department`) | ON_DELETE=PROTECT | Подразделение |
| `role` | CharField(30) | CHOICES, DEFAULT=`EMPLOYEE` | Роль: `ADMIN`, `IT_ASSET_MANAGER`, `FINANCE_MANAGER`, `EMPLOYEE` |
| `status` | CharField(20) | CHOICES, DEFAULT=`ACTIVE` | Статус: `ACTIVE` (Работает), `DISMISSED` (Уволен) |
| `hired_at` | DateField | NULL, BLANK | Дата приема |
| `dismissed_at` | DateField | NULL, BLANK | Дата увольнения (важно для рехарвестинга лицензий) |

#### Таблица `core_lifecyclelog` (Журнал событий ЖЦ)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `entity_type` | CharField(50) | NOT NULL | Тип объекта (`License`, `Installation`, `Workstation`) |
| `entity_id` | PositiveBigIntegerField | NOT NULL, INDEX | ID объекта |
| `entity_repr` | CharField(255) | NOT NULL | Строковое представление объекта |
| `previous_state` | CharField(50) | BLANK | Предыдущее состояние / этап ЖЦ |
| `new_state` | CharField(50) | NOT NULL | Новое состояние / этап ЖЦ |
| `actor` | ForeignKey(`Employee`) | NULL, ON_DELETE=SET_NULL | Кем выполнено действие |
| `comment` | TextField | BLANK | Причина перехода / комментарий |
| `created_at` | DateTimeField | AUTO_NOW_ADD, INDEX | Дата и время события |

---

### 2.2. Модуль `apps.catalog`

#### Таблица `catalog_vendor` (Вендоры)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `name` | CharField(150) | UNIQUE, NOT NULL | Наименование правообладателя |
| `country` | CharField(100) | NOT NULL | Страна юрисдикции |
| `website` | URLField | BLANK | Официальный сайт |
| `support_email` | EmailField | BLANK | Контакт технической/лицензионной поддержки |

#### Таблица `catalog_softwarecategory` (Категории ПО)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `code` | CharField(30) | UNIQUE, NOT NULL | Код категории (`OS`, `DBMS`, `CAD`, `OFFICE`, `SEC`) |
| `name` | CharField(150) | NOT NULL | Наименование категории |

#### Таблица `catalog_licensetype` (Типы лицензирования)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `code` | CharField(30) | UNIQUE, NOT NULL | Код (`PERPETUAL`, `SUBSCRIPTION`, `OEM`, `CONCURRENT`, `FREE`) |
| `name` | CharField(150) | NOT NULL | Наименование типа |
| `is_expirable` | BooleanField | DEFAULT=True | Имеет ли ограниченный срок действия |

#### Таблица `catalog_softwareproduct` (Программные продукты)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `name` | CharField(200) | NOT NULL | Название ПО (напр., `МойОфис Стандартный`) |
| `version` | CharField(50) | NOT NULL | Версия / редакция |
| `vendor` | ForeignKey(`Vendor`) | ON_DELETE=PROTECT | Вендор |
| `category` | ForeignKey(`SoftwareCategory`) | ON_DELETE=PROTECT | Категория ПО |
| `is_domestic_registry` | BooleanField | DEFAULT=False | Включено в Реестр российского ПО Минцифры |
| `registry_number` | CharField(50) | BLANK | Реестровый номер (при наличии) |
| `criticality` | CharField(20) | CHOICES | Критичность: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |

#### Таблица `catalog_workstation` (Рабочие станции и серверы)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `inventory_number` | CharField(50) | UNIQUE, NOT NULL | Инвентарный номер бухгалтерии |
| `hostname` | CharField(100) | UNIQUE, NOT NULL | Сетевое имя (Hostname) |
| `ip_address` | GenericIPAddressField | NULL, BLANK | IP-адрес |
| `device_type` | CharField(20) | CHOICES | Тип: `PC`, `LAPTOP`, `SERVER`, `VM` |
| `os_name` | CharField(100) | NOT NULL | Установленная ОС |
| `department` | ForeignKey(`Department`) | ON_DELETE=PROTECT | Подразделение |
| `employee` | ForeignKey(`Employee`) | NULL, BLANK, SET_NULL | Ответственный пользователь |
| `status` | CharField(20) | CHOICES, DEFAULT=`ACTIVE` | Статус: `ACTIVE` (В работе), `REPAIR` (В ремонте), `DECOMMISSIONED` (Списан) |
| `last_seen_at` | DateTimeField | NULL, BLANK | Время последнего отчета агента инвентаризации |

---

### 2.3. Модуль `apps.licenses`

#### Таблица `licenses_contract` (Договоры поставки)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `contract_number` | CharField(100) | UNIQUE, NOT NULL | Номер договора / сублицензионного соглашения |
| `signed_date` | DateField | NOT NULL | Дата заключения |
| `supplier_name` | CharField(200) | NOT NULL | Наименование поставщика / дистрибьютора |
| `total_amount` | DecimalField(12,2) | NOT NULL | Общая сумма договора, руб. |
| `valid_until` | DateField | NULL, BLANK | Срок действия договора |

#### Таблица `licenses_license` (Лицензии ПО)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `software_product` | ForeignKey(`SoftwareProduct`) | ON_DELETE=PROTECT | Программный продукт |
| `license_type` | ForeignKey(`LicenseType`) | ON_DELETE=PROTECT | Тип лицензии |
| `contract` | ForeignKey(`Contract`) | NULL, BLANK, SET_NULL | Договор поставки |
| `license_key` | CharField(255) | NOT NULL, INDEX | Лицензионный ключ / серийный номер / ID подписки |
| `total_seats` | PositiveIntegerField | DEFAULT=1 | Общая квота (количество рабочих мест / ядер) |
| `unit_cost` | DecimalField(12,2) | DEFAULT=0.00 | Стоимость пакета лицензий, руб. |
| `annual_renewal_cost`| DecimalField(12,2) | DEFAULT=0.00 | Стоимость годового продления / техподдержки, руб. |
| `start_date` | DateField | NOT NULL | Дата начала действия |
| `expiration_date` | DateField | NULL, BLANK, INDEX | Дата окончания действия (`NULL` для бессрочных) |
| `lifecycle_stage` | CharField(20) | CHOICES, DEFAULT=`PLANNED` | Этап ЖЦ: `PLANNED`, `PURCHASED`, `RESERVE`, `ACTIVE`, `EXPIRING`, `EXPIRED`, `RETIRED` |
| `responsible` | ForeignKey(`Employee`) | NULL, BLANK, SET_NULL | Ответственный ИТ-специалист |
| `notes` | TextField | BLANK | Примечания |

#### Таблица `licenses_installation` (Инсталляции ПО на ПК)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `workstation` | ForeignKey(`Workstation`) | ON_DELETE=CASCADE | Рабочая станция |
| `software_product` | ForeignKey(`SoftwareProduct`) | ON_DELETE=PROTECT | Установленный программный продукт |
| `license` | ForeignKey(`License`) | NULL, BLANK, SET_NULL | Привязанная лицензия (`NULL` = нелицензионная установка!) |
| `installed_at` | DateField | NOT NULL | Дата установки |
| `uninstalled_at` | DateField | NULL, BLANK | Дата удаления |
| `is_active` | BooleanField | DEFAULT=True | Активна ли установка в данный момент |
| `discovered_by_agent`| BooleanField | DEFAULT=False | Обнаружена автоматически агентом инвентаризации |

#### Таблица `licenses_softwarerequest` (Заявки на ПО)
| Поле | Тип данных | Ограничения | Описание |
|------|------------|-------------|----------|
| `id` | BigAutoField | PK | Первичный ключ |
| `requester` | ForeignKey(`Employee`) | ON_DELETE=CASCADE | Заявитель |
| `workstation` | ForeignKey(`Workstation`) | NULL, BLANK, SET_NULL | Целевая рабочая станция |
| `software_product` | ForeignKey(`SoftwareProduct`) | ON_DELETE=PROTECT | Запрашиваемое ПО |
| `request_type` | CharField(20) | CHOICES | Тип: `NEW_INSTALL` (Новая установка), `RENEWAL` (Продление) |
| `justification` | TextField | NOT NULL | Производственное обоснование |
| `status` | CharField(20) | CHOICES, DEFAULT=`NEW` | Статус: `NEW`, `APPROVED`, `FULFILLED`, `REJECTED` |
| `allocated_license` | ForeignKey(`License`) | NULL, BLANK, SET_NULL | Выданная по заявке лицензия |
| `reviewed_by` | ForeignKey(`Employee`) | NULL, BLANK, SET_NULL | Кем рассмотрена |
| `created_at` | DateTimeField | AUTO_NOW_ADD | Дата создания заявки |