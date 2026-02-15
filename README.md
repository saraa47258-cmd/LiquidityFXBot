# 🏆 Gold Market Analysis Telegram Bot

بوت تلجرام لتحليل سوق الذهب (XAU/USD) بشكل شامل ودقيق مع إرسال التوصيات تلقائياً.

---

## ✨ المميزات

| الميزة | الوصف |
|--------|-------|
| 📊 تحليل متعدد الأطر الزمنية | 1H, 4H, Daily |
| 📈 RSI | مؤشر القوة النسبية |
| 📉 MACD | تقارب/تباعد المتوسطات |
| 📏 Bollinger Bands | نطاقات بولينجر |
| 📐 Moving Averages | SMA 20/50/200 + EMA 9/21/55 |
| 🔄 Stochastic | المذبذب العشوائي |
| 💪 ADX | مؤشر الاتجاه المتوسط |
| ☁️ Ichimoku Cloud | سحابة إيشيموكو |
| 🌀 Fibonacci | مستويات فيبوناتشي |
| 🔒 Support/Resistance | دعم ومقاومة + محاور |
| 📊 Volume Analysis | تحليل الحجم والسيولة |
| 📊 OBV | حجم التوازن |
| 🕯️ Candlestick Patterns | أنماط الشموع اليابانية |
| 🎯 Auto Signals | إشارات تلقائية مع SL/TP |
| 📊 Charts | شارتات فنية احترافية |
| 🔔 Scheduled Alerts | تنبيهات مجدولة كل ساعة |

---

## 🚀 التشغيل على VPS مع Docker

### المتطلبات
- VPS مع Linux (Ubuntu 20.04+)
- Docker و Docker Compose مثبتان

### الخطوة 1: تثبيت Docker على VPS

```bash
# تحديث النظام
sudo apt update && sudo apt upgrade -y

# تثبيت Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# تثبيت Docker Compose
sudo apt install docker-compose -y

# إضافة المستخدم لمجموعة Docker
sudo usermod -aG docker $USER
```

### الخطوة 2: نقل الملفات إلى VPS

```bash
# من جهازك المحلي
scp -r gold-bot/ user@YOUR_VPS_IP:/home/user/
```

أو باستخدام Git:
```bash
# على VPS
git clone YOUR_REPO_URL
cd gold-bot
```

### الخطوة 3: إعداد التوكن

```bash
cd gold-bot

# تعديل ملف .env (التوكن مضاف مسبقاً)
nano .env
```

### الخطوة 4: بناء وتشغيل البوت

```bash
# بناء الصورة
docker-compose build

# تشغيل البوت
docker-compose up -d

# التحقق من حالة البوت
docker-compose logs -f

# إيقاف البوت
docker-compose down

# إعادة تشغيل البوت
docker-compose restart
```

---

## 📌 أوامر البوت

| الأمر | الوظيفة |
|-------|---------|
| `/start` | بدء البوت وعرض القائمة |
| `/analyze` | تحليل شامل لسوق الذهب |
| `/signal` | إشارة تداول سريعة |
| `/chart` | شارت فني مع المؤشرات |
| `/momentum` | تحليل الزخم بالتفصيل |
| `/sr` | مستويات الدعم والمقاومة |
| `/fib` | مستويات فيبوناتشي |
| `/alerts_on` | تفعيل التنبيهات التلقائية |
| `/alerts_off` | إيقاف التنبيهات |
| `/status` | حالة البوت |
| `/help` | المساعدة |

---

## 📊 كيف يعمل التحليل

### 1. جمع البيانات
- يجلب بيانات الذهب من Yahoo Finance
- يحلل أطر زمنية متعددة (1H, 4H, Daily)

### 2. التحليل الفني
- **RSI**: يكشف مناطق التشبع الشرائي (>70) والبيعي (<30)
- **MACD**: يحدد تقاطعات الشراء والبيع
- **Bollinger Bands**: يكشف التقلبات وفرص الاختراق
- **Stochastic**: يؤكد مناطق التشبع
- **ADX**: يقيس قوة الاتجاه
- **Ichimoku**: يحدد الاتجاه العام والدعم/المقاومة الديناميكية
- **Moving Averages**: تحديد الاتجاه عبر SMA وEMA

### 3. تحليل السيولة والحجم
- مقارنة الحجم الحالي بالمتوسط
- كشف التباين بين السعر والحجم
- تحليل OBV لتأكيد الاتجاه

### 4. توليد الإشارة
- نظام تسجيل من -10 إلى +10
- حساب وقف الخسارة (SL) بناءً على ATR
- 3 أهداف ربح (TP1, TP2, TP3)
- تقييم قوة الإشارة والثقة

---

## 🛠️ إدارة Docker

```bash
# عرض السجلات
docker-compose logs -f --tail=50

# إعادة بناء وتشغيل
docker-compose up -d --build

# حالة الحاوية
docker-compose ps

# الدخول إلى الحاوية
docker exec -it gold-analysis-bot bash

# استخدام الموارد
docker stats gold-analysis-bot
```

---

## ⚠️ تنبيه مهم

> هذا البوت مصمم للأغراض التعليمية والتحليلية فقط.
> التداول في الأسواق المالية ينطوي على مخاطر عالية.
> لا تتداول بأموال لا يمكنك تحمل خسارتها.
> قم دائماً بإدارة المخاطر بشكل صحيح.

---

## 📁 هيكل المشروع

```
gold-bot/
├── bot.py                 # البوت الرئيسي + أوامر Telegram
├── market_analyzer.py     # محرك التحليل الفني الشامل
├── chart_generator.py     # مولد الشارتات الفنية
├── config.py              # الإعدادات والثوابت
├── requirements.txt       # المكتبات المطلوبة
├── Dockerfile             # بناء صورة Docker
├── docker-compose.yml     # تشغيل Docker Compose
├── .env                   # التوكن والمتغيرات
├── .dockerignore          # ملفات مستثناة من Docker
└── .gitignore             # ملفات مستثناة من Git
```
