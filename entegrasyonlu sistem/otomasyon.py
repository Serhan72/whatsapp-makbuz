import customtkinter as ctk
from tkinter import messagebox, simpledialog
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import pdfkit
from jinja2 import Environment, FileSystemLoader
from datetime import datetime
import os
import re
import sqlite3
import sys

import utils

# --- WKHTMLTOPDF YOLUNU AYARLAMA (EXE UYUMLU) ---
if getattr(sys, 'frozen', False):
    # EXE ise: EXE dosyasının yanındaki klasörü al
    application_path = utils.get_app_data_path()
else:
    # Normal ise: Dosyanın olduğu klasörü al
    application_path = utils.get_app_data_path()

# wkhtmltopdf.exe dosyasının tam yolunu oluştur
# NOT: Klasör yapın şöyle olmalı: Ana Klasör -> wkhtmltopdf -> bin -> wkhtmltopdf.exe
wkhtmltopdf_path = os.path.join(application_path, "wkhtmltopdf", "bin", "wkhtmltopdf.exe")

# Konfigürasyonu bu yola göre yap
config = pdfkit.configuration(wkhtmltopdf=wkhtmltopdf_path)

# ------------------------------------------------
import time




class MakbuzSistemi(ctk.CTkToplevel):
    def __init__(self, parent=None, db_adi="giyim.db"):
        super().__init__(parent)
        self.db_adi = db_adi

        self.title("Dara Otomasyon (V27 - Final AI)")
        self.geometry("450x600")
        self.attributes("-topmost", True)

        self.lbl_baslik = ctk.CTkLabel(self, text="SİPARİŞ SİSTEMİ", font=("Arial", 20, "bold"))
        self.lbl_baslik.pack(pady=20)

        self.lbl_uyari = ctk.CTkLabel(self,
                                      text="⚠️ 1. ADIM: WhatsApp'ta 'Detayları Görüntüle'ye bas.\n⚠️ 2. ADIM: Buradaki butona bas.",
                                      text_color="#FF5555", font=("Arial", 12, "bold"))
        self.lbl_uyari.pack(pady=10)

        self.btn_islem = ctk.CTkButton(self,
                                       text="VERİLERİ ÇEK & YAZDIR",
                                       height=60,
                                       fg_color="#2CC218",
                                       hover_color="#1E8E10",
                                       font=("Arial", 16, "bold"),
                                       command=self.islem_baslat)
        self.btn_islem.pack(pady=30, padx=30, fill="x")

        self.lbl_durum = ctk.CTkLabel(self, text="Hazır", text_color="gray")
        self.lbl_durum.pack(side="bottom", pady=20)

        self.driver = None

    # --- 0. CHROME BAŞLAT ---
    def chrome_baslat(self):
        if self.driver is not None:
            try:
                self.driver.current_url
                return self.driver
            except:
                self.driver = None

        try:
            chrome_options = Options()
            app_data_path = os.getenv('LOCALAPPDATA')
            profil_yolu = os.path.join(app_data_path, "DaraOtomasyon_WhatsApp_User")

            if not os.path.exists(profil_yolu): os.makedirs(profil_yolu)

            chrome_options.add_argument(f"user-data-dir={profil_yolu}")
            chrome_options.add_argument("--log-level=3")
            chrome_options.add_argument("--start-maximized")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)

            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.get("https://web.whatsapp.com")
            return self.driver
        except Exception as e:
            messagebox.showerror("Hata", f"Chrome Hatası: {e}")
            return None

    # --- 1. NOKTA ATIŞI TELEFON BULUCU (V27) ---
    def telefon_bul_odakli(self, adres_metni=None):
        """
        Sadece #main (Ana Sohbet) Header'ına ve Adres Mesajına bakar.
        Sol paneldeki listeyi KESİNLİKLE okumaz.
        """
        aday_numaralar = []

        # Regex Listesi (Sıfırlı, Sıfırsız, +90'lı)
        regex_list = [
            r'(\+90\s?\d{3}\s?\d{3}\s?\d{2}\s?\d{2})',
            r'(05\d{2}\s?\d{3}\s?\d{2}\s?\d{2})',
            r'(?<!\d)(5\d{9})(?!\d)'
        ]

        kaynaklar = []

        # KAYNAK 1: ANA SOHBET BAŞLIĞI (#main header)
        # Sol tarafı (side) değil, sadece aktif sohbetin tepesini alır.
        try:
            # CSS Selector ile sadece ana panelin header'ını hedefliyoruz
            main_header = self.driver.find_element(By.CSS_SELECTOR, "#main header")
            kaynaklar.append(main_header.text)

            # Başlığın içindeki gizli textleri de al (Numara bazen title'da gizlidir)
            spans = main_header.find_elements(By.TAG_NAME, "span")
            for s in spans:
                t = s.get_attribute("title")
                if t: kaynaklar.append(t)
        except:
            print("Header bulunamadı")

        # KAYNAK 2: Adres Metni
        if adres_metni: kaynaklar.append(adres_metni)

        # NOT: document.body.innerText YOK! Sol tarafa bakmak yasak.

        # TARAMA
        for kaynak in kaynaklar:
            for pattern in regex_list:
                match = re.search(pattern, kaynak)
                if match:
                    ham_no = match.group(0)
                    temiz_no = ham_no.replace(" ", "").replace("-", "").replace("+90", "0")

                    if len(temiz_no) == 10 and temiz_no.startswith("5"):
                        temiz_no = "0" + temiz_no

                    if len(temiz_no) == 11 and temiz_no.startswith("05"):
                        if temiz_no not in aday_numaralar:
                            aday_numaralar.append(temiz_no)

        if aday_numaralar:
            return aday_numaralar[0]
        return None

    # --- 2. ZEKİ ADRES AYIRICI (V23 RESTORE EDİLDİ) ---
    def adres_isim_ayir_v23(self, ham_metin):
        if not ham_metin or ham_metin == "-": return "Müşteri", "-"

        kelimeler = ham_metin.split()

        # Suffix: Kendinden öncekini adrese çeker
        suffix_belirtecler = ["mah", "mah.", "mahallesi", "cad", "cad.", "cadde", "sok", "sokak", "sk", "sk.", "cd",
                              "cd.", "blv", "yol", "küme", "site", "apt", "evleri","sitesi","sitesi"]

        # Prefix: Kendisinden sonrası adrestir
        prefix_belirtecler = [
            "merkez", "ilçe", "tilmerç", "kültür", "meydan", "no:", "daire", "kat", "blok",
            "batman", "istanbul", "ankara", "izmir", "bursa", "antalya", "adana", "konya", "gaziantep", "şanlıurfa",
            "kocaeli", "mersin", "diyarbakır", "hatay", "manisa", "kayseri", "samsun", "balıkesir", "kahramanmaraş",
            "van", "aydın", "tekirdağ", "sakarya", "denizli", "muğla", "eskişehir", "mardin", "malatya", "trabzon",
            "erzurum", "ordu", "afyon", "sivas", "tokat", "zonguldak", "kütahya", "adıyaman", "çorum", "elazığ", "ağrı",
            "yalova", "çanakkale", "osmaniye", "şırnak", "giresun", "isparta", "yozgat", "muş", "düzce", "aksaray",
            "bolu", "niğde", "uşak", "edirne", "kırklareli", "bitlis", "kastamonu", "karaman", "bingöl", "kars",
            "kırıkkale", "hakkari", "nevşehir", "siirt", "burdur", "bilecik", "sinop", "bartın", "erzincan", "kırşehir",
            "karabük", "çankırı", "artvin", "gümüşhane", "ığdır", "kilis", "bayburt", "ardahan", "tunceli"
        ]

        bolme_indeksi = -1

        for i, kelime in enumerate(kelimeler):
            temiz = kelime.lower().replace(".", "").replace(",", "")

            # Kural A: Suffix
            if temiz in suffix_belirtecler:
                if i > 0:
                    bolme_indeksi = i - 1
                else:
                    bolme_indeksi = i
                break

                # Kural B: Prefix
            if temiz in prefix_belirtecler:
                bolme_indeksi = i
                break

        if bolme_indeksi > 0:
            isim = " ".join(kelimeler[:bolme_indeksi]).title()
            adres = " ".join(kelimeler[bolme_indeksi:])
            if len(isim) > 40: return "Müşteri", ham_metin
            return isim, adres

        if "," in ham_metin:
            parcalar = ham_metin.split(',', 1)
            return parcalar[0].strip().title(), parcalar[1].strip()

        return "Müşteri", ham_metin

    # --- 3. VERİLERİ TOPLA ---
    def verileri_topla(self):
        try:
            # ÜRÜN VE ADRES İÇİN GENİŞ OKUMA YAPABİLİRİZ
            # (Çünkü ürün adı sol listede yazmaz, karışmaz)
            body_text = self.driver.find_element(By.TAG_NAME, "body").text
            satirlar = body_text.split('\n')

            urunler = []  # Birden fazla ürün için liste
            toplam_fiyat = 0
            adres = None

            # ADRES BULMA
            adres_keys = ["mah", "cad", "sok", "sk", "no:", "merkez", "batman", "karaman", "istanbul", "cd", "cd.",
                          "blv", "yol", "daire"]
            for s_idx, satir in enumerate(reversed(satirlar)):
                real_idx = len(satirlar) - 1 - s_idx
                kucuk = satir.lower()
                if "sipariş" in kucuk or "görüntüle" in kucuk or "yazın" in kucuk or "mesaj" in kucuk: continue

                if any(k in kucuk for k in adres_keys) and len(satir) > 10:
                    adres = satir
                    
                    # Üst satırda müşteri adı olabilir (enter ile ayrılmış bilgi)
                    if real_idx > 0:
                        ust_satir = satirlar[real_idx - 1].strip()
                        ust_kucuk = ust_satir.lower()
                        yasakli_ust = ["sipariş", "görüntüle", "yazın", "mesaj", "beklemede", 
                                       "toplam", "adet", "detay", "durum", "xxx", "tl",
                                       "ürün", "güncelle", "onay"]
                        # Üst satır: kısa, adres anahtar kelimesi içermeyen, sayı içermeyen metin = isim
                        ust_has_adres_key = any(k in ust_kucuk for k in adres_keys)
                        ust_has_yasakli = any(y in ust_kucuk for y in yasakli_ust)
                        ust_has_number = bool(re.search(r'\d', ust_satir))
                        if (ust_satir and len(ust_satir) < 40 and len(ust_satir) > 2
                                and not ust_has_adres_key and not ust_has_yasakli and not ust_has_number):
                            adres = ust_satir + " " + adres
                    
                    # Alt satırda telefon numarası olabilir
                    if real_idx + 1 < len(satirlar):
                        alt_satir = satirlar[real_idx + 1].strip()
                        # Telefon regex kontrolü
                        tel_match = re.search(r'(?:\+90\s?)?0?5\d[\d\s]{8,}', alt_satir)
                        if tel_match:
                            adres = adres + " " + alt_satir
                    
                    break

            # ÜRÜN VE FİYAT BULMA
            i = 0
            while i < len(satirlar):
                satir = satirlar[i]
                kucuk = satir.lower().strip()
                
                # "X Adet" pattern'ini ara
                adet_match = re.search(r'(\d+)\s*adet', kucuk, re.IGNORECASE)
                if adet_match:
                    adet = int(adet_match.group(1))
                    
                    # Önceki satırlarda ürün adını ara (boş veya çok kısa satırları atla)
                    urun_adi = None
                    yasakli = ["sipariş", "beklemede", "görüntüle", "toplam", "durum", "güncelle", "detay"]
                    for geri in range(1, min(4, i + 1)):
                        aday = satirlar[i - geri].strip()
                        if not aday or len(aday) < 2:
                            continue
                        if any(y in aday.lower() for y in yasakli):
                            continue
                        # Sadece fiyat olan satırları atla
                        if re.match(r'^[XXx\s\d.,]+$', aday):
                            continue
                        urun_adi = aday
                        break
                    
                    if urun_adi:
                        # Sonraki satırlarda fiyat ara
                        fiyat = 0
                        for j in range(i+1, min(i+4, len(satirlar))):
                            next_satir = satirlar[j]
                            # "XXX" veya "TL" içeren satır fiyattır
                            if "xxx" in next_satir.lower() or "tl" in next_satir.lower():
                                f = self.fiyat_parse_et(next_satir)
                                if f > 0:
                                    fiyat = f
                                    break
                        
                        urunler.append({
                            "ad": urun_adi,
                            "adet": adet,
                            "fiyat": fiyat
                        })
                
                # Toplam fiyatı bul
                if "toplam" in kucuk and ("xxx" in kucuk or "tl" in kucuk):
                    f = self.fiyat_parse_et(satir)
                    if f > 0:
                        toplam_fiyat = f
                
                i += 1

            # FALLBACK 1: Sipariş no'dan ürün bul
            if not urunler:
                for k, s in enumerate(satirlar):
                    if "sipariş no" in s.lower():
                        if k + 1 < len(satirlar): 
                            urunler = [{"ad": satirlar[k + 1].strip(), "adet": 1, "fiyat": toplam_fiyat}]
                            break
            
            # FALLBACK 2: Sohbet mesajlarından ürün çıkar
            # WhatsApp mesajında "ürün1, ürün2, ürün3" formatında yazılır
            if not urunler:
                for satir in satirlar:
                    kucuk = satir.lower().strip()
                    # Sipariş mesajındaki ürün listesini bul (virgülle ayrılmış, kısa)
                    if "," in satir and len(satir) < 200:
                        # UI satırlarını atla
                        if any(y in kucuk for y in ["sipariş", "görüntüle", "yazın", "mesaj", "http", "www"]):
                            continue
                        parcalar = [p.strip() for p in satir.split(",") if p.strip()]
                        if len(parcalar) >= 2 and all(len(p) < 50 for p in parcalar):
                            for parca in parcalar:
                                urunler.append({"ad": parca, "adet": 1, "fiyat": 0})
                            break

            return urunler, toplam_fiyat, adres

        except Exception as e:
            print(f"Veri toplama hatası: {e}")
            return [], 0, None

    def fiyat_parse_et(self, metin):
        try:
            temiz = metin.replace("XXX", "").replace("xxx", "").strip()
            sayilar = re.findall(r'[\d.,]+', temiz)
            if sayilar:
                son_sayi = sayilar[-1]
                if any(c.isdigit() for c in son_sayi):
                    return float(son_sayi.replace('.', '').replace(',', '.'))
        except:
            pass
        return 0

    # --- ANA İŞLEM ---
    def islem_baslat(self):
        self.lbl_durum.configure(text="Okunuyor...", text_color="yellow")
        self.update()

        driver = self.chrome_baslat()
        if not driver:
            self.lbl_durum.configure(text="Bağlantı Hatası", text_color="red");
            return

        try:
            # A) VERİLERİ ÇEK
            wa_urunler, wa_toplam_fiyat, wa_adres_raw = self.verileri_topla()

            # B) TELEFONU BUL (YENİ ODAKLI MOD)
            baslik_tel = self.telefon_bul_odakli(wa_adres_raw)

            # C) İSİM VE ADRESİ AYIR (V23 Zekası)
            final_isim = "Müşteri"
            final_adres = "-"

            if wa_adres_raw:
                isim_aday, adres_aday = self.adres_isim_ayir_v23(wa_adres_raw)
                if isim_aday: final_isim = isim_aday
                if adres_aday: final_adres = adres_aday

            # D) TEMİZLİK (Adres içinden telefonu sil)
            if baslik_tel and final_adres != "-":
                final_adres = re.sub(r'(?:\+90|0)?5\d{9}', '', final_adres).strip()

            # Header'da isim varsa ve biz bulamadıysak onu al
            # BURADA DA ODAKLI ARAMA: Sadece #main header'a bakıyoruz
            if not baslik_tel and final_isim == "Müşteri":
                try:
                    header = driver.find_element(By.CSS_SELECTOR, "#main header")
                    header_lines = header.text.split('\n')
                    if header_lines: final_isim = header_lines[0]
                except:
                    pass

            # E) GUI EKSİK TAMAMLAMA
           # if wa_toplam_fiyat == 0: 
            #    wa_toplam_fiyat = self.gui_input_al("Toplam Fiyat", "Toplam fiyat bulunamadı:")
            
            if not wa_urunler: 
                # Ürün listesi boşsa manuel giriş iste
                urun_adi = self.gui_string_al("Ürün", "Ürün adı bulunamadı:")
                if urun_adi:
                    wa_urunler = [{"ad": urun_adi, "adet": 1, "fiyat": wa_toplam_fiyat}]
                else:
                    self.lbl_durum.configure(text="İptal", text_color="white")
                    return
            
            if final_adres == "-" or len(final_adres) < 5: 
                final_adres = self.gui_string_al("Adres", "Adres bulunamadı:") or "-"
            
            if not baslik_tel: 
                baslik_tel = self.gui_string_al("Telefon", f"'{final_isim}' tel no:") or "-"

            # F) ÜRÜN EŞLEŞTİRME VE DB
            final_urunler_db = []
            for urun in wa_urunler:
                final_urun_db = self.urun_eslestir_ve_sec(urun["ad"])
                if not final_urun_db:
                    self.lbl_durum.configure(text="İptal", text_color="white")
                    return
                
                # Fiyat kontrolü - eğer WhatsApp'tan gelen fiyat varsa onu kullan
                final_fiyat_tutar = urun["fiyat"] if urun["fiyat"] > 0 else final_urun_db.get('fiyat', 0)
                
                final_urunler_db.append({
                    "db_data": final_urun_db,
                    "adet": urun["adet"],
                    "fiyat": final_fiyat_tutar
                })

            # TOPLAM FİYATI ÜRÜNLERDEN HESAPLA (WhatsApp'tan okunamadıysa veya 0 ise)
            hesaplanan_toplam = sum(u["adet"] * u["fiyat"] for u in final_urunler_db)
            if wa_toplam_fiyat == 0 and hesaplanan_toplam > 0:
                wa_toplam_fiyat = hesaplanan_toplam
            elif hesaplanan_toplam > 0 and wa_toplam_fiyat != hesaplanan_toplam:
                # Ürün fiyatları değiştiyse (DB'den farklı fiyat geldiyse) güncelle
                wa_toplam_fiyat = hesaplanan_toplam

            # ONAY MESAJI OLUŞTUR
            msg_parts = [f"👤 İsim: {final_isim}", f"📞 Tel: {baslik_tel}", f"📍 Adres: {final_adres}", ""]
            msg_parts.append("📦 ÜRÜNLER:")
            
            for idx, urun_info in enumerate(final_urunler_db, 1):
                db_data = urun_info["db_data"]
                adet = urun_info["adet"]
                fiyat = urun_info["fiyat"]
                msg_parts.append(f"  {idx}. {db_data['ad']} - {adet} Adet - {fiyat:.2f} TL")
            
            msg_parts.append("")
            msg_parts.append(f"💰 TOPLAM: {wa_toplam_fiyat:.2f} TL")
            msg_parts.append("")
            msg_parts.append("Onaylıyor musun?")
            
            msg = "\n".join(msg_parts)

            if not messagebox.askyesno("Onay", msg):
                self.lbl_durum.configure(text="İptal", text_color="white");
                return

            # G) DB İŞLEMLERİ
            for urun_info in final_urunler_db:
                db_data = urun_info["db_data"]
                adet = urun_info["adet"]
                fiyat = urun_info["fiyat"]
                
                if 'stok' in db_data and db_data['stok'] > 0:
                    self.satisi_veritabanina_isle(db_data, adet, fiyat * adet, final_isim)

            # H) PDF BAS
            self.pdf_bas(final_isim, final_adres, baslik_tel, final_urunler_db, wa_toplam_fiyat)

        except Exception as e:
            messagebox.showerror("Hata", f"Hata: {str(e)}")
            self.lbl_durum.configure(text="Hata", text_color="red")

    # --- GUI/DB YARDIMCILAR ---
    def gui_input_al(self, baslik, mesaj):
        dialog = ctk.CTkInputDialog(text=mesaj, title=baslik)
        inp = dialog.get_input();
        try:
            return float(inp.replace(',', '.')) if inp else 0
        except:
            return 0

    def gui_string_al(self, baslik, mesaj):
        return simpledialog.askstring(baslik, mesaj)

    def urun_eslestir_ve_sec(self, wa_urun_adi):
        eslesenler = self.veritabanindan_urun_ara(wa_urun_adi)
        if not eslesenler: return {"ad": wa_urun_adi, "varyant": "Standart", "fiyat": 0, "stok": 0}
        if len(eslesenler) == 1: return eslesenler[0]
        secilen = [None]
        dialog = ctk.CTkToplevel(self)
        dialog.title("Seçim")
        dialog.geometry("400x350")
        dialog.attributes("-topmost", True)
        ctk.CTkLabel(dialog, text=f"'{wa_urun_adi}' seç:", font=("Arial", 14)).pack(pady=10)

        def sec(u):
            secilen[0] = u; dialog.destroy()

        for urun in eslesenler: ctk.CTkButton(dialog, text=f"{urun['ad']} ({urun['fiyat']} TL)",
                                              command=lambda u=urun: sec(u)).pack(pady=5)
        self.wait_window(dialog)
        return secilen[0]

    def veritabanindan_urun_ara(self, aranan_isim):
        try:
            conn = sqlite3.connect(self.db_adi)
            cursor = conn.cursor()
            cursor.execute("SELECT name, variant, price, stock FROM products WHERE name LIKE ?",
                           ('%' + aranan_isim + '%',))
            sonuclar = cursor.fetchall()
            conn.close()
            return [{"ad": u[0], "varyant": u[1], "fiyat": u[2], "stok": u[3]} for u in sonuclar]
        except:
            return []

    def satisi_veritabanina_isle(self, urun, adet, toplam_fiyat, musteri):
        try:
            conn = sqlite3.connect(self.db_adi)
            cursor = conn.cursor()
            cursor.execute("UPDATE products SET stock = stock - ? WHERE name = ? AND variant = ?",
                           (adet, urun['ad'], urun['varyant']))
            tarih = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                "INSERT INTO sales (product_name, variant, quantity, total_price, customer_name, date) VALUES (?, ?, ?, ?, ?, ?)",
                (urun['ad'], urun['varyant'], adet, toplam_fiyat, musteri, tarih))
            conn.commit()
            conn.close()
        except:
            pass

    def pdf_bas(self, ad, adres, tel, urunler_listesi, toplam_fiyat):
        try:
            proje_klasoru = utils.get_base_path()
            env = Environment(loader=FileSystemLoader(proje_klasoru))
            template = env.get_template("sablon.html")
            
            # Ürünleri template için hazırla
            urunler_template = []
            for urun_info in urunler_listesi:
                db_data = urun_info["db_data"]
                adet = urun_info["adet"]
                fiyat = urun_info["fiyat"]
                toplam_urun = adet * fiyat
                
                urunler_template.append({
                    "urun_adi": db_data['ad'],
                    "varyant": db_data.get('varyant', 'Standart'),
                    "birim_fiyat": "{:,.2f}".format(fiyat),
                    "adet": str(adet),
                    "toplam": "{:,.2f}".format(toplam_urun)
                })
            
            template_vars = {
                "logo_yolu": os.path.join(proje_klasoru, "logo.png"),
                "makbuz_no": datetime.now().strftime("%Y%m%d-%H%M"), 
                "tarih": datetime.now().strftime("%d.%m.%Y"),
                "musteri_adi": ad, 
                "musteri_adres": adres, 
                "musteri_tel": tel,
                "urunler": urunler_template,  # Ürün listesi
                "toplam_tutar": "{:,.2f}".format(toplam_fiyat)
            }
            
            html = template.render(template_vars)
            dosya = f"Makbuz_{ad.replace(' ', '_')}.pdf"
            yol = os.path.join(proje_klasoru, dosya)
            pdfkit.from_string(html, yol, configuration=config, options={"enable-local-file-access": ""})
            os.startfile(yol)
            self.lbl_durum.configure(text="✅ Tamamlandı!", text_color="green")
        except Exception as e:
            messagebox.showerror("PDF Hatası", str(e))


if __name__ == "__main__":
    app = ctk.CTk()
    MakbuzSistemi(app, db_adi="magaza.db")
    app.mainloop()