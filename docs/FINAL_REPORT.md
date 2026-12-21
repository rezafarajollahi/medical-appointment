# گزارش نهایی پروژه نوبت‌دهی آنلاین پزشکی (۳.۵)
درس برنامه‌نویسی وب - Django + PostgreSQL

## ۱. معرفی پروژه
سامانه نوبت‌دهی آنلاین پزشکی برای مشاهده پزشکان، جستجو بر اساس نام و تخصص،
مشاهده زمان‌های آزاد، دریافت و لغو نوبت، ثبت نظر و مدیریت برنامه حضور پزشک.

تکنولوژی‌ها: Python، Django، PostgreSQL، Bootstrap، Vazirmatn، jdatetime، Fetch/AJAX

## ۲. نقش‌های سیستم
- بیمار: جستجو، مشاهده پزشک و زمان آزاد، رزرو و لغو نوبت، داشبورد من، ثبت نظر
- پزشک: تکمیل پروفایل، تعریف ساعات حضور و عدم حضور، مشاهده نوبت‌ها و اطلاعات بیمار، ثبت نتیجه
- مدیر سیستم: تایید پزشک (is_verified)، مدیریت تخصص‌ها، مدیریت کاربران (از /admin/)

## ۳. وب‌اپلیکیشن‌ها
| اپ | مسئولیت |
|---|---|
| accounts | کاربر سفارشی، نقش، پروفایل بیمار، ثبت‌نام، ورود، فعال‌سازی ایمیل، گروه‌ها |
| doctors | تخصص، پروفایل پزشک، برنامه حضور، عدم حضور، لیست و جزئیات پزشک، API جستجو |
| appointments | رزرو و لغو نوبت، نظر، پیام نوبت، داشبورد بیمار، نوبت‌های پزشک |

## ۴. نمودار فرآیندهای سیستم
- نمودارهای فاز ۱: `docs/phase1/process-*.md` و `er-diagram.md`
- نمودارهای UML تحویل استاد: `docs/uml/`
  - `use_case.png` : تعامل هر ۳ نقش با سیستم
  - `activity1_availability.png` : تعریف ساعات حضور
  - `activity2_book.png` : دریافت نوبت
  - `activity3_cancel.png` : لغو نوبت
  - `activity4_review.png` : ثبت امتیاز و نظر
- هر Activity دارای Swimlane بیمار/پزشک و سیستم، لوزی تصمیم، مسیر خطا و شروع/پایان است.

## ۵. توضیح فرآیندها به تفکیک وب‌اپلیکیشن

### ۵.۱ accounts
۱. ثبت‌نام بیمار/پزشک: ساخت کاربر با is_active=False
۲. ارسال لینک فعال‌سازی به ایمیل (در توسعه در ترمینال چاپ می‌شود)
۳. باز کردن لینک `/accounts/activate/<uid>/<token>/` و فعال شدن + عضویت در گروه
۴. ورود با نام کاربری و رمز. کاربر غیرفعال پیام «هنوز فعال نشده» می‌گیرد.
۵. تکمیل پروفایل بیمار.

### ۵.۲ doctors
۱. صفحه اصلی: جستجو + تخصص‌ها + بازدیدهای اخیر (سشن)
۲. لیست پزشکان: فقط bookable یعنی فعال + تاییدشده + کاربر فعال
۳. جستجوی زنده با AJAX بدون رفرش + صفحه‌بندی ۶ تایی
۴. جزئیات پزشک: اطلاعات مطب، زمان آزاد ۱۴ روز آینده، نظرات
۵. پنل پزشک: آمار، نوبت‌های امروز، ویرایش مشخصات، برنامه حضور و عدم حضور

### ۵.۳ appointments
۱. رزرو: انتخاب ساعت -> صفحه تایید -> بررسی مجدد آزاد بودن + تراکنش + قفل ردیف پزشک
۲. جلوگیری از رزرو تکراری با UniqueConstraint روی doctor+date+start (به‌جز لغوشده)
۳. جلوگیری از تداخل نوبت خود بیمار
۴. لغو: فقط نوبت آینده و متعلق به خود بیمار، سپس آزادسازی ساعت
۵. نظر: فقط برای نوبت completed و فقط یک بار، امتیاز ۱ تا ۵
۶. پزشک: مشاهده نوبت‌ها در ۴ تب امروز/پیش‌رو/گذشته/لغوشده + ثبت completed/no_show

## ۶. مدل‌ها و روابط
- User (سفارشی): username، email یکتا، phone، national_id، role=patient/doctor
- PatientProfile: ۱ به ۱ با User، تاریخ تولد، جنسیت، توضیح پزشکی
- Specialty: نام، slug، is_active
- DoctorProfile: ۱ به ۱ با User، * به ۱ با Specialty، کد نظام پزشکی یکتا، آدرس مطب، هزینه، مدت ویزیت، is_verified، is_active
- DoctorAvailability: * به ۱ با DoctorProfile، weekday شنبه=۰، ساعت شروع/پایان، اعتبار اختیاری، کنترل تداخل در clean
- DoctorTimeOff: * به ۱ با DoctorProfile، تاریخ + ساعت اختیاری (خالی = کل روز)
- Appointment: * به ۱ با User بیمار (PROTECT برای دکتر)، تاریخ، شروع/پایان، status، دلیل لغو، ایندکس دکتر+تاریخ
- Review: ۱ به ۱ با Appointment، rating ۱ تا ۵، فقط برای completed
- AppointmentNotification: * به ۱ با Appointment و User، نوع confirmation/reminder/cancellation

رابطه کلیدی: User مرکز کاربران، DoctorProfile مرکز برنامه، Appointment حلقه اتصال بیمار-پزشک-نظر-پیام است.

## ۷. Manager ها و دلیل تعریف
دلیل کلی: حذف کوئری تکراری از ویوها، خوانایی، امنیت (عدم نمایش پزشک تاییدنشده).

| Manager | متدهای مهم | دلیل |
|---|---|---|
| UserManager | patients()، doctors()، active() | جدا کردن بیمار/پزشک فعال |
| PatientProfileManager | with_medical_notes()، complete() | گزارش پزشکی |
| SpecialtyManager | active() | فقط تخصص فعال در فرم و سایت |
| DoctorProfileManager | bookable()، with_avg_rating()، search() | شرط اصلی نمایش + جستجو + میانگین امتیاز |
| DoctorAvailabilityManager | active()، for_doctor()، overlapping() | برنامه پزشک + کنترل تداخل |
| DoctorTimeOffManager | upcoming()، for_doctor()، on_date() | فقط عدم حضور آینده |
| AppointmentManager | upcoming()، past()، today()، for_patient()، for_doctor()، cancellable() | تب‌های نوبت + بهینه select_related |
| ReviewManager | visible()، for_doctor()، average_for_doctor() | فقط نظر قابل نمایش |
| AppointmentNotificationManager | pending()، failed()، for_recipient() | صف ارسال پیام |

مثال: `DoctorProfile.objects.bookable()` و `Appointment.objects.upcoming()`

## ۸. View های تعریف‌شده
| اپ | View | آدرس | دسترسی | کار |
|---|---|---|---|---|
| doctors | home | / | همه | صفحه اصلی + سرچ + تخصص |
| doctors | doctor_list | /doctors/ | همه | لیست + سرچ + Pagination + سشن/کوکی |
| doctors | doctor_search_api | /doctors/api/search/ | همه | JSON برای AJAX |
| doctors | doctor_detail | /doctors/<id>/ | همه | جزئیات + زمان آزاد + نظر |
| doctors | dashboard | /doctors/panel/ | پزشک + view_appointment | آمار و نوبت امروز |
| doctors | profile_edit | /doctors/panel/profile/ | پزشک + change_doctorprofile | تکمیل مشخصات |
| doctors | schedule | /doctors/panel/schedule/ | پزشک + view_availability | نمایش برنامه |
| doctors | availability_create/delete | .../schedule/... | پزشک + add/delete | افزودن/حذف بازه |
| doctors | timeoff_create/delete | .../time-off/... | پزشک + add/delete | ثبت/حذف مرخصی |
| appointments | book | /appointments/book/... | بیمار + add_appointment | تایید و ثبت نوبت |
| appointments | patient_dashboard | /appointments/dashboard/ | بیمار + view_appointment | آمار + نوبت بعدی |
| appointments | my_appointments | /appointments/mine/ | بیمار + view_appointment | جدول نوبت‌ها |
| appointments | cancel | /appointments/<id>/cancel/ | بیمار + change_appointment | لغو با دلیل |
| appointments | review_create | /appointments/<id>/review/ | بیمار + add_review | ثبت نظر |
| appointments | doctor_appointments | /appointments/doctor/ | پزشک + view_appointment | ۴ تب نوبت |
| appointments | doctor_appointment_detail | /appointments/doctor/<id>/ | پزشک + view_appointment | جزئیات + بیمار |
| appointments | update_status | /appointments/doctor/<id>/status/ | پزشک + change_appointment | completed/no_show |
| accounts | signup_patient/doctor | /accounts/signup/... | مهمان | ثبت‌نام + ایمیل فعال‌سازی |
| accounts | activate | /accounts/activate/... | مهمان | فعال‌سازی با توکن |
| accounts | patient_profile_edit | /accounts/profile/ | بیمار + change_patientprofile | پروفایل بیمار |
| accounts | login/logout/dashboard | /accounts/... | - | ورود استاندارد جنگو |

## ۹. Form ها
SignUpForm، LoginForm (پیام فعال‌نشده)، PatientProfileForm، DoctorProfileForm،
DoctorAvailabilityForm، DoctorTimeOffForm، DoctorSearchForm، BookingForm، CancelForm، ReviewForm

## ۱۰. Session و Cookie
| کلید | نوع | کاربرد |
|---|---|---|
| recently_viewed_doctors | سشن | ۵ پزشک اخیر برای بازدیدهای اخیر |
| last_search | سشن | آخرین جستجو |
| last_booking_id | سشن | آخرین نوبت ثبت‌شده در نشست |
| bookings_this_session | سشن | شمارش رزرو نشست |
| doctor_scope | سشن | ماندن تب نوبت پزشک |
| home_visits | کوکی ۳۰ روزه | شمارش بازدید خانه |
| doctor_list_visits | کوکی ۳۰ روزه | شمارش بازدید لیست |
| last_doctor_id | کوکی ۳۰ روزه | آخرین پزشک دیده‌شده |
| bookings_total | کوکی ۳۰ روزه | کل رزروهای مرورگر |

نمایش اضافه حذف شده و فقط «بازدیدهای اخیر» به شکل حرفه‌ای مانده است.
کوکی‌ها از F12 > Application > Cookies قابل مشاهده‌اند.

## ۱۱. Logging
۳ لاگر جدا: accounts، doctors، appointments
خروجی: ترمینال + `logs/accounts.log` + `logs/doctors.log` + `logs/appointments.log`
رزرو/لغو/ورود با INFO، تلاش ناموفق و تداخل با WARNING ثبت می‌شود.
فایل‌های log در gitignore هستند و روی گیت نمی‌روند.

## ۱۲. تایید با ایمیل
- EMAIL_BACKEND=console برای نمایش در ترمینال
- توکن با PasswordResetTokenGenerator سفارشی
- کاربر جدید is_active=False، بعد از کلیک فعال + عضو گروه + لاگین خودکار

## ۱۳. Permission
- ۲ گروه: patient و doctor با دستور `setup_groups`
- عضویت خودکار در activate و seed_data
- دکوراتورهای patient_permission_required و doctor_profile_permission_required
- بیمار به پنل پزشک و پزشک به داشبورد بیمار دسترسی ندارد.

## ۱۴. Pagination و AJAX
- Paginator هر صفحه ۶ پزشک
- API: `/doctors/api/search/?q=&specialty=&page=` خروجی JSON
- Fetch در `/` و `/doctors/` با debounce ۴۰۰ms، بدون رفرش
- مدرک: تب Network مرورگر درخواست api/search

## ۱۵. داشبورد اختصاصی
- پزشک: شمارش پیش‌رو و کل + نوبت امروز
- بیمار جدید: شمارش پیش‌رو/انجام‌شده/لغوشده + کارت نوبت بعدی + بازدید اخیر

## ۱۶. بهینه‌سازی تمپلیت
- ارث‌بری از base.html، استایل جدا `static/css/style.css`
- include برای form_fields، doctor_card، pagination
- تاریخ شمسی با jdatetime + فیلتر jalali_date/jalali_full/fa_digits
- اعداد فارسی، کوئری بهینه با select_related و annotate

## ۱۷. تست‌ها
۴۲ تست در ۳ فایل accounts/tests.py، doctors/tests.py، appointments/tests.py
پوشش: منیجر، گروه، ثبت‌نام و فعال‌سازی، لاگین فعال/غیرفعال، دسترسی،
رزرو موفق، رزرو تکراری، تداخل بیمار، پزشک تاییدنشده، لغو، نظر،
Pagination، API، سشن/کوکی، داشبوردها.
اجرا: `python manage.py test` -> OK

## ۱۸. نحوه اجرا
```bash
pip install -r requirements.txt
# ساخت دیتابیس medical_appointment_db و کاربر medical_user در PostgreSQL
python manage.py migrate
python manage.py seed_data
python manage.py setup_groups
python manage.py createsuperuser
python manage.py runserver