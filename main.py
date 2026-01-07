from fastapi import FastAPI, HTTPException
import requests
from bs4 import BeautifulSoup
import time
from threading import Thread

app = FastAPI(title="Syrian Lira API", description="API to get SYP rates from sp-today")

# تخزين البيانات
cached_data = {
    "usd": {"buy": 0, "sell": 0, "last_updated": None},
}

def clean_number(text):
    """
    دالة صغيرة لتحويل النص "12,350" إلى رقم صحيح 12350
    تحذف الفواصل وأي مسافات
    """
    if not text:
        return 0
    clean_text = text.replace(',', '').replace('SYP', '').strip()
    try:
        return int(clean_text)
    except ValueError:
        return 0

def scrape_sp_today():
    url = "https://sp-today.com/en/currency/us_dollar"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }
    
    print("🔄 جاري تحديث الأسعار من sp-today...")
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # --- المنطق الجديد بناءً على الـ HTML اللي جبته ---
            
            # 1. البحث عن الفقرة التي تحتوي كلمة Buy
            # نستخدم دالة lambda للتأكد من وجود الكلمة حتى لو كان حولها مسافات
            buy_label = soup.find(lambda tag: tag.name == "p" and "Buy" in tag.text)
            
            # 2. البحث عن الفقرة التي تحتوي كلمة Sell
            sell_label = soup.find(lambda tag: tag.name == "p" and "Sell" in tag.text)
            
            if buy_label and sell_label:
                # نأخذ العنصر الأب (div) ثم نبحث بداخله عن السعر
                # هيكلية الموقع: Div -> P(Label) + P(Price Container) -> Span(Number)
                
                # الحصول على الـ P المجاور للـ Label (اللي فيه السعر)
                buy_price_container = buy_label.find_next_sibling("p")
                sell_price_container = sell_label.find_next_sibling("p")
                
                # استخراج النص من الـ span الأول داخل هذا الـ P
                buy_text = buy_price_container.find("span").text
                sell_text = sell_price_container.find("span").text
                
                # تنظيف الأرقام
                buy_price = clean_number(buy_text)
                sell_price = clean_number(sell_text)
                
                cached_data["usd"] = {
                    "buy": buy_price,
                    "sell": sell_price,
                    "last_updated": time.strftime("%Y-%m-%d %H:%M:%S")
                }
                print(f"✅ تم التحديث: شراء {buy_price} - مبيع {sell_price}")
            else:
                print("❌ لم يتم العثور على عناصر Buy/Sell في الصفحة")
                
        else:
            print(f"❌ فشل الاتصال: {response.status_code}")
            
    except Exception as e:
        print(f"⚠️ حدث خطأ أثناء السحب: {e}")

# تشغيل السكريبت في الخلفية
def background_updater():
    # تحديث فوري عند التشغيل
    scrape_sp_today() 
    while True:
        time.sleep(300) # انتظار 5 دقائق
        scrape_sp_today()

@app.on_event("startup")
async def startup_event():
    thread = Thread(target=background_updater)
    thread.daemon = True
    thread.start()

@app.get("/")
def home():
    return {"message": "Welcome to Syrian Lira API. Go to /docs to see usage."}

@app.get("/api/v1/rates")
def get_rates():
    if cached_data["usd"]["last_updated"] is None:
        return {"status": "loading", "message": "Fetching data..."}
    
    return {
        "currency": "USD",
        "buy": cached_data["usd"]["buy"],
        "sell": cached_data["usd"]["sell"],
        "last_updated": cached_data["usd"]["last_updated"],
        "source": "sp-today"
    }