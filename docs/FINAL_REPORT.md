# گزارش نهایی پروژه نوبت‌دهی آنلاین پزشکی (۳.۵)
درس برنامه‌نویسی وب — Django + PostgreSQL

## ۱. مشخصات پروژه
- عنوان: سامانه نوبت‌دهی آنلاین پزشکی
- تکنولوژی: Python، Django، PostgreSQL، Bootstrap، jdatetime
- اپلیکیشن‌ها: accounts، doctors، appointments
- نقش‌ها: بیمار، پزشک، مدیر سیستم
- ریپو: شاخه main شامل کد + بکاپ + همین گزارش

## ۲. معرفی سیستم و نقش‌ها
این سامانه برای دریافت نوبت از پزشکان و متخصصان است.

**بیمار:** مشاهده و جستجوی پزشک، مشاهده زمان آزاد، دریافت و لغو نوبت، داشبورد من، ثبت نظر.

**پزشک:** تکمیل مشخصات و تخصص، تعریف ساعات حضور و عدم حضور، مشاهده نوبت‌ها و اطلاعات بیمار، ثبت نتیجه ویزیت.

**مدیر سیستم:** تایید پزشک با `is_verified`، مدیریت تخصص‌ها و کاربران از `/admin/`.

## ۳. وب‌اپلیکیشن‌ها
| اپ | مسئولیت |
|---|---|
| accounts | کاربر سفارشی، نقش، پروفایل بیمار، ثبت‌نام، ورود، فعال‌سازی ایمیل، گروه‌ها |
| doctors | تخصص، پروفایل پزشک، برنامه حضور، عدم حضور، لیست و جزئیات، API جستجو |
| appointments | رزرو و لغو نوبت، نظر، پیام نوبت، داشبورد بیمار، نوبت‌های پزشک |

## ۴. نمودار فرآیندهای وب‌سایت

### ۴.۱ فرآیند تعریف ساعات حضور پزشک
```mermaid
flowchart TD
    S1([شروع]) --> A1[ورود پزشک به بخش برنامه حضور]
    A1 --> B1[ثبت روز و ساعات حضور]
    B1 --> C1{بازه معتبر است؟}
    C1 -- خیر --> E1[نمایش خطای بازه نامعتبر]
    E1 --> B1
    C1 -- بله --> D1{تداخل دارد؟}
    D1 -- بله --> E2[نمایش خطای تداخل زمانی]
    E2 --> B1
    D1 -- خیر --> F1[ذخیره و پیام موفقیت]
    F1 --> T1([پایان])
```

### ۴.۲ فرآیند دریافت نوبت توسط بیمار
```mermaid
flowchart TD
    S2([شروع]) --> A2[انتخاب پزشک]
    A2 --> B2{پزشک فعال و تاییدشده؟}
    B2 -- خیر --> E3[خطای عدم دسترسی]
    E3 --> T2a([پایان])
    B2 -- بله --> C2[محاسبه زمان آزاد]
    C2 --> D2{زمان آزاد هست؟}
    D2 -- خیر --> E4[پیام نبود زمان]
    E4 --> T2b([پایان])
    D2 -- بله --> F2[انتخاب و تایید زمان توسط بیمار]
    F2 --> G2{زمان هنوز آزاد؟}
    G2 -- خیر --> E5[خطای رزرو شدن]
    E5 --> F2
    G2 -- بله --> H2{بیمار تداخل دارد؟}
    H2 -- بله --> E6[خطای تداخل نوبت]
    E6 --> F2
    H2 -- خیر --> I2[ثبت نوبت و پیام تایید]
    I2 --> T2([پایان])
```

### ۴.۳ فرآیند لغو نوبت
```mermaid
flowchart TD
    S3([شروع]) --> A3[انتخاب نوبت و تایید لغو]
    A3 --> B3{مال همین بیمار؟}
    B3 -- خیر --> E7[خطای عدم دسترسی]
    E7 --> T3a([پایان])
    B3 -- بله --> C3{قابل لغو است؟}
    C3 -- خیر --> E8[خطای وضعیت نامعتبر]
    E8 --> T3b([پایان])
    C3 -- بله --> D3{زمان نگذشته؟}
    D3 -- خیر --> E9[خطای گذشته بودن]
    E9 --> T3c([پایان])
    D3 -- بله --> F3[لغو و آزادسازی زمان]
    F3 --> G3[ثبت پیام لغو]
    G3 --> T3([پایان])
```

### ۴.۴ فرآیند ثبت امتیاز و نظر
```mermaid
flowchart TD
    S4([شروع]) --> A4[انتخاب نوبت و ثبت نظر]
    A4 --> B4{مال همین بیمار؟}
    B4 -- خیر --> E10[خطای عدم دسترسی]
    E10 --> T4a([پایان])
    B4 -- بله --> C4{تکمیل شده؟}
    C4 -- خیر --> E11[خطای تکمیل نشدن]
    E11 --> T4b([پایان])
    C4 -- بله --> D4{قبلا نظر داده؟}
    D4 -- بله --> E12[خطای تکراری]
    E12 --> T4c([پایان])
    D4 -- خیر --> F4{امتیاز 1 تا 5؟}
    F4 -- خیر --> E13[خطای امتیاز]
    E13 --> T4d([پایان])
    F4 -- بله --> G4[ذخیره نظر]
    G4 --> T4([پایان])
```

## ۵. توضیح فرآیندها به تفکیک وب‌اپلیکیشن

### ۵.۱ accounts
1. ثبت‌نام بیمار/پزشک با `SignUpForm` و ساخت کاربر `is_active=False`
2. ارسال لینک فعال‌سازی به ایمیل. در محیط توسعه در ترمینال چاپ می‌شود.
3. باز کردن لینک `activate`، فعال شدن، عضویت در گروه، لاگین خودکار
4. ورود با `LoginForm`. کاربر غیرفعال پیام فعال‌نشده می‌گیرد.
5. تکمیل پروفایل بیمار با `PatientProfileForm`

### ۵.۲ doctors
1. صفحه اصلی: جستجو + تخصص‌ها + بازدیدهای اخیر از سشن
2. لیست پزشکان: فقط `bookable` یعنی فعال + تاییدشده + کاربر فعال
3. جستجوی زنده با Fetch بدون رفرش + صفحه‌بندی ۶ تایی
4. جزئیات پزشک: اطلاعات مطب، زمان آزاد ۱۴ روز آینده، نظرات
5. پنل پزشک: آمار، نوبت امروز، ویرایش مشخصات، برنامه حضور و عدم حضور

### ۵.۳ appointments
1. رزرو: انتخاب ساعت، صفحه تایید، بررسی مجدد، تراکنش + قفل ردیف پزشک
2. جلوگیری از تکراری با `UniqueConstraint` روی دکتر + تاریخ + ساعت به‌جز لغوشده
3. جلوگیری از تداخل نوبت خود بیمار
4. لغو فقط برای نوبت آینده متعلق به خود بیمار، بعد آزادسازی ساعت
5. نظر فقط برای `completed` و فقط یک بار، امتیاز ۱ تا ۵
6. پزشک: ۴ تب امروز/پیش‌رو/گذشته/لغوشده + ثبت `completed` و `no_show`

## ۶. مدل‌ها و روابط بین آنها

| مدل | اپ | فیلدهای کلیدی | رابطه |
|---|---|---|---|
| User | accounts | username، email یکتا، role | سفارشی با `AUTH_USER_MODEL` |
| PatientProfile | accounts | تاریخ تولد، جنسیت، توضیح پزشکی | ۱ به ۱ با User |
| Specialty | doctors | نام، slug، is_active | ۱ به * با DoctorProfile |
| DoctorProfile | doctors | کد نظام پزشکی، آدرس مطب، هزینه، مدت ویزیت، is_verified | ۱ به ۱ با User |
| DoctorAvailability | doctors | weekday، شروع/پایان، اعتبار | * به ۱ با DoctorProfile |
| DoctorTimeOff | doctors | تاریخ، ساعت اختیاری | * به ۱ با DoctorProfile |
| Appointment | appointments | تاریخ، شروع/پایان، status، دلیل لغو | * به ۱ با بیمار و پزشک |
| Review | appointments | rating، comment | ۱ به ۱ با Appointment |
| AppointmentNotification | appointments | نوع، کانال، وضعیت | * به ۱ با Appointment و User |

```mermaid
erDiagram
    USER ||--o| PATIENT_PROFILE : has
    USER ||--o| DOCTOR_PROFILE : has
    SPECIALTY ||--o{ DOCTOR_PROFILE : includes
    DOCTOR_PROFILE ||--o{ DOCTOR_AVAILABILITY : defines
    DOCTOR_PROFILE ||--o{ DOCTOR_TIME_OFF : has
    DOCTOR_PROFILE ||--o{ APPOINTMENT : receives
    USER ||--o{ APPOINTMENT : books
    APPOINTMENT ||--o| REVIEW : has
    APPOINTMENT ||--o{ APPOINTMENT_NOTIFICATION : generates
```

نکته کلیدی: `Appointment` حلقه اتصال بیمار، پزشک، نظر و پیام است. ایندکس روی دکتر + تاریخ برای سرعت دارد.

## ۷. معرفی Manager ها و دلیل تعریف آنها
دلیل کلی: حذف کوئری تکراری از ویو، خوانایی، امنیت.

| Manager | متد مهم | دلیل |
|---|---|---|
| UserManager | patients، doctors، active | جدا کردن بیمار/پزشک فعال |
| PatientProfileManager | with_medical_notes | گزارش پزشکی |
| SpecialtyManager | active | فقط تخصص فعال |
| DoctorProfileManager | bookable، with_avg_rating، search | شرط نمایش + جستجو + امتیاز |
| DoctorAvailabilityManager | for_doctor، overlapping | برنامه پزشک + کنترل تداخل |
| DoctorTimeOffManager | upcoming، on_date | فقط مرخصی آینده |
| AppointmentManager | upcoming، past، today، for_patient، for_doctor، cancellable | تب‌ها + بهینه select_related |
| ReviewManager | visible، for_doctor | فقط نظر قابل نمایش |
| AppointmentNotificationManager | pending، failed | صف پیام |

مثال: `DoctorProfile.objects.bookable()` و `Appointment.objects.upcoming()`

## ۸. معرفی View های تعریف شده
| View | آدرس | دسترسی | کار |
|---|---|---|---|
| home | / | همه | صفحه اصلی |
| doctor_list | /doctors/ | همه | لیست + سرچ + Pagination |
| doctor_search_api | /doctors/api/search/ | همه | JSON برای AJAX |
| doctor_detail | /doctors/id/ | همه | جزئیات + زمان آزاد |
| dashboard | /doctors/panel/ | پزشک | آمار و نوبت امروز |
| profile_edit | /doctors/panel/profile/ | پزشک | تکمیل مشخصات |
| schedule | /doctors/panel/schedule/ | پزشک | برنامه حضور |
| availability_create/delete | .../schedule/... | پزشک | افزودن/حذف بازه |
| timeoff_create/delete | .../time-off/... | پزشک | مرخصی |
| book | /appointments/book/... | بیمار | ثبت نوبت |
| patient_dashboard | /appointments/dashboard/ | بیمار | آمار + نوبت بعدی |
| my_appointments | /appointments/mine/ | بیمار | جدول نوبت‌ها |
| cancel | /appointments/id/cancel/ | بیمار | لغو |
| review_create | /appointments/id/review/ | بیمار | ثبت نظر |
| doctor_appointments | /appointments/doctor/ | پزشک | ۴ تب نوبت |
| doctor_appointment_detail | /appointments/doctor/id/ | پزشک | جزئیات + بیمار |
| update_status | /appointments/doctor/id/status/ | پزشک | completed/no_show |
| signup_patient/doctor | /accounts/signup/... | مهمان | ثبت‌نام |
| activate | /accounts/activate/... | مهمان | فعال‌سازی |
| patient_profile_edit | /accounts/profile/ | بیمار | پروفایل |

## ۹. موارد فاز ۳ و ۴
- Session: پزشک اخیر، آخرین جستجو، آخرین نوبت، تب پزشک
- Cookie سی روزه: شمارش بازدید، آخرین پزشک، کل رزرو
- Logging: سه لاگر جدا در `logs/`
- Email: فعال‌سازی با توکن، `is_active=False` تا کلیک
- Permission: گروه patient و doctor + دکوراتور
- Pagination: هر صفحه ۶ پزشک
- AJAX: Fetch در `/` و `/doctors/`
- داشبورد: جدا برای بیمار و پزشک
- تست: ۴۲ تست، `python manage.py test` باید OK بده
- تمپلیت: ارث‌بری + include + تاریخ شمسی + اعداد فارسی

## ۱۰. نحوه اجرا
```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py setup_groups
python manage.py createsuperuser
python manage.py runserver
```

## ۱۱. کاربران تستی
رمز همه: `Test@12345`
بیمار: patient1, patient2, patient3
پزشک تاییدشده: dr_ahmadi, dr_karimi, dr_mousavi
پزشک تاییدنشده برای تست: dr_rahimi

## ۱۲. بکاپ
- `backup/db_backup_phase1.sql` تا `db_backup_phase4.sql`
- کد + بکاپ + همین گزارش روی شاخه main