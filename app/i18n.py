CATEGORIES = {
    "fuel": ("စက်သုံးဆီ", "Fuel"), "toll_gate": ("တိုးဂိတ်ခ", "Toll gate"),
    "checkpoint_fee": ("စစ်ဆေးရေးဂိတ်ကြေး", "Checkpoint fee"),
    "vehicle_maint": ("ယာဉ်ပြုပြင်ခ", "Vehicle maintenance"),
    "stock_purchase": ("ကုန်ဝယ်", "Stock purchase"), "revenue": ("ဝင်ငွေ", "Revenue"),
    "other": ("အခြား", "Other"),
}
T = {
    "help": ("/new_trip <အမည်> - ခရီးစဉ်အသစ်\n/switch_trip - ခရီးစဉ်ပြောင်း\n/summary - အနှစ်ချုပ်\n"
             "/export pdf|jpg - ဖိုင်ထုတ်\n/undo - နောက်ဆုံးစာရင်းဖျက်\n/lang mm|en - ဘာသာစကား\n\n"
             "ဥပမာ - 95 RON ဆီ - ၁၅၀,၀၀၀ ကျပ်",
             "/new_trip <name> - start a trip\n/switch_trip - change trip\n/summary - totals\n"
             "/export pdf|jpg - download report\n/undo - remove last entry\n/lang mm|en - language\n\n"
             "Example: 95 RON oil - 150,000ks"),
    "no_trip": ("ခရီးစဉ်မရှိသေးပါ။ /new_trip ဖားအံ ဟု ရိုက်ပါ။", "No active trip. Try /new_trip Hpa-An"),
    "trip_new": ("ခရီးစဉ်အသစ် ဖွင့်ပြီးပါပြီ - {name}", "New trip started: {name}"),
    "trip_on": ("ယခုခရီးစဉ် - {name}", "Active trip: {name}"),
    "pick": ("ခရီးစဉ်ရွေးပါ", "Choose a trip"),
    "need_name": ("အသုံးပြုပုံ - /new_trip ဖားအံ (စာလုံး ၈၀ အထိ)", "Usage: /new_trip Hpa-An (max 80 characters)"),
    "lang_ok": ("မြန်မာဘာသာ သို့ ပြောင်းပြီးပါပြီ", "Language set to English"),
    "saved": ("✅ မှတ်ပြီး", "✅ Saved"),
    "check": ("⚠️ မှန်ပါသလား (အတည်ပြုမှ ပေါင်းထည့်မည်)", "⚠️ Is this right? (counted only after you confirm)"),
    "confirmed": ("✅ အတည်ပြုပြီး", "✅ Confirmed"), "cancelled": ("❌ ပယ်ဖျက်ပြီး", "❌ Cancelled"),
    "gone": ("ဤစာရင်းကို ဆောင်ရွက်ပြီးဖြစ်ပါသည်", "Already handled"),
    "yes": ("မှန်တယ်", "Confirm"), "no": ("ဖျက်မယ်", "Cancel"),
    "no_amount": ("ငွေပမာဏ မဖတ်နိုင်ပါ - {note}", "I couldn't read an amount for: {note}"),
    "unknown": ("နားမလည်ပါ။ /help ကြည့်ပါ။", "I didn't understand that. See /help"),
    "llm_down": ("ယခု စာဖတ်၍မရပါ။ မမှတ်ရသေးပါ၊ ထပ်ပို့ပါ။", "I couldn't process that. Nothing was saved; please resend."),
    "undone": ("ဖျက်ပြီး - {line}", "Removed: {line}"),
    "empty": ("စာရင်းမရှိသေးပါ", "No entries yet"),
    "revenue": ("ဝင်ငွေ", "Revenue"), "expense": ("အသုံးစရိတ်", "Expenses"),
    "net": ("အသားတင်အမြတ်", "Net profit"), "loss": ("အသားတင်အရှုံး", "Net loss"),
    "pending": ("⚠️ အတည်မပြုရသေးသော စာရင်း {n} ခု (မပေါင်းထားပါ)", "⚠️ {n} unconfirmed entries (not counted)"),
    "all_trips": ("ခရီးစဉ်အားလုံး", "All trips"),
    "today": ("ယနေ့", "Today"), "yesterday": ("မနေ့က", "Yesterday"),
    "no_match": ("ထိုခရီးစဉ် မတွေ့ပါ", "Trip not found"),
    "need_fmt": ("/export pdf သို့မဟုတ် /export jpg", "Use /export pdf or /export jpg"),
    "date": ("ရက်စွဲ", "Date"), "category": ("အမျိုးအစား", "Category"),
    "note": ("မှတ်ချက်", "Note"), "amount": ("ကျပ်", "MMK"),
}


def t(key: str, lang: str, **kw) -> str:
    return T[key][0 if lang == "mm" else 1].format(**kw)


def cat(c: str, lang: str) -> str:
    return CATEGORIES[c][0 if lang == "mm" else 1]


def money(n: int, lang: str) -> str:
    return f"{n:,} {'ကျပ်' if lang == 'mm' else 'MMK'}"
