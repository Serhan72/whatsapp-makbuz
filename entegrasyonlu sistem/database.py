# -*- coding: utf-8 -*-
"""
Giyim Mağazası - SQLite Veritabanı Modülü
Ürün + Varyant yapısı: Aynı ürünün farklı beden/renkleri tek ürün altında toplanır.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

import utils
DB_PATH = utils.get_app_data_path() / "magaza.db"


def get_connection():
    """Veritabanı bağlantısı döndürür."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Tabloları oluşturur. Eski şemadan yeni şemaya geçiş desteği."""
    try:
        conn = get_connection()
        cur = conn.cursor()

        # Eski Urunler tablosu var mı kontrol et (beden, renk her satırda)
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Urunler'")
        eski_urunler_var = cur.fetchone() is not None

        if eski_urunler_var:
            cur.execute("PRAGMA table_info(Urunler)")
            cols = [row[1] for row in cur.fetchall()]
            if "beden" in cols and "renk" in cols:
                # Eski şema: Her satır = bir varyant. Migration yap.
                _migrate_old_schema(cur)
                conn.commit()
                conn.close()
                return

        # Yeni şema: Urunler (ana) + UrunVaryantlari
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Urunler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                urun_adi TEXT NOT NULL,
                kategori TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS UrunVaryantlari (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                urun_id INTEGER NOT NULL,
                beden TEXT NOT NULL,
                renk TEXT NOT NULL,
                stok_adedi INTEGER DEFAULT 0,
                alis_fiyati REAL DEFAULT 0,
                satis_fiyati REAL NOT NULL,
                resim_yolu TEXT,
                FOREIGN KEY (urun_id) REFERENCES Urunler(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Satislar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                varyant_id INTEGER NOT NULL,
                miktar INTEGER NOT NULL,
                birim_fiyat REAL NOT NULL,
                toplam_tutar REAL NOT NULL,
                odeme_yontemi TEXT NOT NULL,
                tarih TEXT NOT NULL,
                FOREIGN KEY (varyant_id) REFERENCES UrunVaryantlari(id)
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS Giderler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tarih TEXT NOT NULL,
                tutar REAL NOT NULL,
                aciklama TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS StokGirisleri (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                varyant_id INTEGER NOT NULL,
                miktar INTEGER NOT NULL,
                birim_maliyet REAL NOT NULL,
                tarih TEXT NOT NULL,
                FOREIGN KEY (varyant_id) REFERENCES UrunVaryantlari(id)
            )
        """)
        
        # resim_yolu migration check
        cur.execute("PRAGMA table_info(UrunVaryantlari)")
        cols = [row[1] for row in cur.fetchall()]
        if "resim_yolu" not in cols:
            cur.execute("ALTER TABLE UrunVaryantlari ADD COLUMN resim_yolu TEXT")
            
        # Soft delete için 'aktif' sütunu ekle
        cur.execute("PRAGMA table_info(Urunler)")
        cols = [row[1] for row in cur.fetchall()]
        if "aktif" not in cols:
            cur.execute("ALTER TABLE Urunler ADD COLUMN aktif INTEGER DEFAULT 1")
            
        cur.execute("PRAGMA table_info(UrunVaryantlari)")
        cols = [row[1] for row in cur.fetchall()]
        if "aktif" not in cols:
            cur.execute("ALTER TABLE UrunVaryantlari ADD COLUMN aktif INTEGER DEFAULT 1")

        # Satış anındaki alış fiyatını saklamak için Satislar tablosuna alis_fiyati sütunu ekle
        cur.execute("PRAGMA table_info(Satislar)")
        satis_cols = [row[1] for row in cur.fetchall()]
        if "alis_fiyati" not in satis_cols:
            cur.execute("ALTER TABLE Satislar ADD COLUMN alis_fiyati REAL")
            # Mevcut satış kayıtlarını, o anki varyant alış fiyatıyla doldur
            cur.execute("""
                UPDATE Satislar
                SET alis_fiyati = (
                    SELECT v.alis_fiyati
                    FROM UrunVaryantlari v
                    WHERE v.id = Satislar.varyant_id
                )
                WHERE alis_fiyati IS NULL
            """)

        conn.commit()
        conn.close()
    except sqlite3.Error as e:
        raise RuntimeError(f"Veritabanı başlatma hatası: {e}") from e


def _migrate_old_schema(cur):
    """Eski Urunler (beden+renk her satırda) -> Urunler + UrunVaryantlari."""
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='UrunVaryantlari'")
    if cur.fetchone():
        return  # Zaten migrate edilmiş

    cur.execute("""
        CREATE TABLE Urunler_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            urun_adi TEXT NOT NULL,
            kategori TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE UrunVaryantlari (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            urun_id INTEGER NOT NULL,
            beden TEXT NOT NULL,
            renk TEXT NOT NULL,
            stok_adedi INTEGER DEFAULT 0,
            alis_fiyati REAL DEFAULT 0,
            satis_fiyati REAL NOT NULL,
            resim_yolu TEXT,
            FOREIGN KEY (urun_id) REFERENCES Urunler_new(id)
        )
    """)
    # Eski Urunler'dan veri taşı
    cur.execute("SELECT id, urun_adi, kategori, beden, renk, alis_fiyati, satis_fiyati, stok_adedi FROM Urunler")
    eski_satirlar = cur.fetchall()
    eski_id_to_yeni_varyant = {}
    urun_adi_to_id = {}
    for r in eski_satirlar:
        eid, ad, kat, beden, renk, alis, satis, stok = r
        beden = beden or ""
        renk = renk or ""
        if ad not in urun_adi_to_id:
            cur.execute("INSERT INTO Urunler_new (urun_adi, kategori) VALUES (?, ?)", (ad, kat or ""))
            urun_adi_to_id[ad] = cur.lastrowid
        urun_id = urun_adi_to_id[ad]
        cur.execute(
            """INSERT INTO UrunVaryantlari (urun_id, beden, renk, stok_adedi, alis_fiyati, satis_fiyati)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (urun_id, beden, renk, stok or 0, alis or 0, satis or 0),
        )
        eski_id_to_yeni_varyant[eid] = cur.lastrowid

    # Satislar: urun_id -> varyant_id (eski urun_id aslında varyant gibiydi)
    cur.execute("PRAGMA table_info(Satislar)")
    satis_cols = [c[1] for c in cur.fetchall()]
    if "varyant_id" not in satis_cols:
        cur.execute("""
            CREATE TABLE Satislar_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                varyant_id INTEGER NOT NULL,
                miktar INTEGER NOT NULL,
                birim_fiyat REAL NOT NULL,
                toplam_tutar REAL NOT NULL,
                odeme_yontemi TEXT NOT NULL,
                tarih TEXT NOT NULL,
                FOREIGN KEY (varyant_id) REFERENCES UrunVaryantlari(id)
            )
        """)
        cur.execute("SELECT id, urun_id, miktar, toplam_tutar, odeme_yontemi, tarih FROM Satislar")
        for row in cur.fetchall():
            sid, urun_id, miktar, toplam, odeme, tarih = row
            varyant_id = eski_id_to_yeni_varyant.get(urun_id)
            if varyant_id is not None:
                birim = toplam / miktar if miktar else 0
                cur.execute(
                    "INSERT INTO Satislar_new (varyant_id, miktar, birim_fiyat, toplam_tutar, odeme_yontemi, tarih) VALUES (?, ?, ?, ?, ?, ?)",
                    (varyant_id, miktar, birim, toplam, odeme, tarih),
                )
        cur.execute("DROP TABLE Satislar")
        cur.execute("ALTER TABLE Satislar_new RENAME TO Satislar")

    # StokGirisleri: urun_id -> varyant_id
    cur.execute("PRAGMA table_info(StokGirisleri)")
    sg_cols = [c[1] for c in cur.fetchall()]
    if "varyant_id" not in sg_cols and "urun_id" in sg_cols:
        cur.execute("""
            CREATE TABLE StokGirisleri_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                varyant_id INTEGER NOT NULL,
                miktar INTEGER NOT NULL,
                birim_maliyet REAL NOT NULL,
                tarih TEXT NOT NULL,
                FOREIGN KEY (varyant_id) REFERENCES UrunVaryantlari(id)
            )
        """)
        cur.execute("SELECT id, urun_id, miktar, birim_maliyet, tarih FROM StokGirisleri")
        for row in cur.fetchall():
            _, urun_id, miktar, maliyet, tarih = row
            varyant_id = eski_id_to_yeni_varyant.get(urun_id)
            if varyant_id is not None:
                cur.execute(
                    "INSERT INTO StokGirisleri_new (varyant_id, miktar, birim_maliyet, tarih) VALUES (?, ?, ?, ?)",
                    (varyant_id, miktar, maliyet, tarih),
                )
        cur.execute("DROP TABLE StokGirisleri")
        cur.execute("ALTER TABLE StokGirisleri_new RENAME TO StokGirisleri")

    cur.execute("DROP TABLE Urunler")
    cur.execute("ALTER TABLE Urunler_new RENAME TO Urunler")


# --- Ürün (ana) işlemleri ---

def urun_ekle_ana(urun_adi: str, kategori: str = "") -> Optional[int]:
    """Yeni ana ürün ekler. Varyantlar ayrı eklenir."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO Urunler (urun_adi, kategori) VALUES (?, ?)", (urun_adi.strip(), kategori or ""))
        uid = cur.lastrowid
        conn.commit()
        conn.close()
        return uid
    except sqlite3.Error:
        return None


def urun_ana_sil(urun_id: int) -> bool:
    """Ana ürünü ve tüm varyantlarını SOFT siler (aktif=0). Geçmiş raporlar bozulmaz."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        # Varyantları pasif yap
        cur.execute("UPDATE UrunVaryantlari SET aktif = 0 WHERE urun_id = ?", (urun_id,))
        # Ana ürünü pasif yap
        cur.execute("UPDATE Urunler SET aktif = 0 WHERE id = ?", (urun_id,))
        conn.commit()
        ok = cur.rowcount > 0
        conn.close()
        return ok
    except sqlite3.Error:
        return False


# --- Varyant (beden+renk) işlemleri ---

def varyant_ekle(urun_id: int, beden: str, renk: str, alis_fiyati: float, satis_fiyati: float, stok_adedi: int = 0, resim_yolu: str = None) -> Optional[int]:
    """Ürün için yeni beden+renk varyantı ekler."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO UrunVaryantlari (urun_id, beden, renk, alis_fiyati, satis_fiyati, stok_adedi, resim_yolu)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (urun_id, (beden or "").strip(), (renk or "").strip(), alis_fiyati, satis_fiyati, stok_adedi or 0, resim_yolu),
        )
        vid = cur.lastrowid
        if stok_adedi and stok_adedi > 0:
            tarih = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                "INSERT INTO StokGirisleri (varyant_id, miktar, birim_maliyet, tarih) VALUES (?, ?, ?, ?)",
                (vid, stok_adedi, alis_fiyati, tarih),
            )
        conn.commit()
        conn.close()
        return vid
    except sqlite3.Error:
        return None


def varyant_sil(varyant_id: int) -> bool:
    """Varyantı SOFT siler (aktif=0). Geçmiş raporlar bozulmaz."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("UPDATE UrunVaryantlari SET aktif = 0 WHERE id = ?", (varyant_id,))
        conn.commit()
        ok = cur.rowcount > 0
        conn.close()
        return ok
    except sqlite3.Error:
        return False


def varyant_stok_guncelle(varyant_id: int, yeni_stok: int) -> bool:
    """Varyant stok adedini günceller. Artış varsa StokGirisleri kaydı oluşturur."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT stok_adedi, alis_fiyati FROM UrunVaryantlari WHERE id = ?", (varyant_id,))
        row = cur.fetchone()
        if row:
            eski_stok = row["stok_adedi"]
            alis_fiyati = row["alis_fiyati"] or 0
            cur.execute("UPDATE UrunVaryantlari SET stok_adedi = ? WHERE id = ?", (yeni_stok, varyant_id))
            if yeni_stok > eski_stok:
                eklenen = yeni_stok - eski_stok
                tarih = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                cur.execute(
                    "INSERT INTO StokGirisleri (varyant_id, miktar, birim_maliyet, tarih) VALUES (?, ?, ?, ?)",
                    (varyant_id, eklenen, float(alis_fiyati), tarih),
                )
        conn.commit()
        ok = cur.rowcount > 0
        conn.close()
        return ok
    except sqlite3.Error:
        return False


def varyant_fiyat_guncelle(varyant_id: int, alis_fiyati: float, satis_fiyati: float) -> bool:
    """Varyant alış ve satış fiyatlarını günceller."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute(
            "UPDATE UrunVaryantlari SET alis_fiyati = ?, satis_fiyati = ? WHERE id = ?",
            (alis_fiyati, satis_fiyati, varyant_id)
        )
        conn.commit()
        ok = cur.rowcount > 0
        conn.close()
        return ok
    except sqlite3.Error:
        return False


def tum_urunler_grup_varyant() -> list:
    """Tüm AKTİF (silinmemiş) ürünleri varyantlarıyla gruplu döndürür."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        # Sadece aktif ürünleri çek
        cur.execute("SELECT id, urun_adi, kategori FROM Urunler WHERE aktif = 1 ORDER BY urun_adi")
        urunler = [dict(r) for r in cur.fetchall()]
        
        # Sadece aktif varyantları çek
        cur.execute(
            """SELECT id, urun_id, beden, renk, stok_adedi, alis_fiyati, satis_fiyati, resim_yolu
               FROM UrunVaryantlari 
               WHERE aktif = 1
               ORDER BY beden, renk"""
        )
        varyantlar = [dict(r) for r in cur.fetchall()]
        conn.close()
        v_by_urun = {}
        for v in varyantlar:
            uid = v["urun_id"]
            if uid not in v_by_urun:
                v_by_urun[uid] = []
            v_by_urun[uid].append(v)
        result = []
        for u in urunler:
            result.append({"urun": u, "varyantlar": v_by_urun.get(u["id"], [])})
        return result
    except sqlite3.Error:
        return []


def stokta_olan_varyantlar() -> list:
    """Stok > 0 olan varyantları ürün bilgisiyle döndürür (satış ekranı için)."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT v.id AS varyant_id, v.urun_id, v.beden, v.renk, v.stok_adedi, v.alis_fiyati, v.satis_fiyati, v.resim_yolu,
                   u.urun_adi, u.kategori
            FROM UrunVaryantlari v
            JOIN Urunler u ON v.urun_id = u.id
            WHERE v.aktif = 1 AND u.aktif = 1 AND v.stok_adedi > 0
            ORDER BY u.urun_adi, v.beden, v.renk
        """)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def dusuk_stok_varyantlar(esik: int = 5) -> list:
    """Stok adedi eşikten az varyantları ürün adıyla döndürür."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT v.*, u.urun_adi
            FROM UrunVaryantlari v
            JOIN Urunler u ON v.urun_id = u.id
            WHERE v.aktif = 1 AND u.aktif = 1 AND v.stok_adedi < ? AND v.stok_adedi >= 0
            ORDER BY v.stok_adedi
        """, (esik,))
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


# --- Satış işlemleri ---

def satis_ekle(varyant_id: int, miktar: int, birim_fiyat: float, toplam_tutar: float, odeme_yontemi: str) -> bool:
    """Satış kaydı ekler ve varyant stokunu düşer. Alış fiyatını satış anında kaydeder."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        tarih = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Satış anındaki alış fiyatını al (sonradan değişse bile bu kayıt korunur)
        cur.execute("SELECT alis_fiyati FROM UrunVaryantlari WHERE id = ?", (varyant_id,))
        row = cur.fetchone()
        alis_fiyati = float(row["alis_fiyati"]) if row and row["alis_fiyati"] else 0.0
        cur.execute(
            """INSERT INTO Satislar (varyant_id, miktar, birim_fiyat, toplam_tutar, odeme_yontemi, tarih, alis_fiyati)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (varyant_id, miktar, birim_fiyat, toplam_tutar, odeme_yontemi, tarih, alis_fiyati),
        )
        cur.execute("UPDATE UrunVaryantlari SET stok_adedi = stok_adedi - ? WHERE id = ?", (miktar, varyant_id))
        conn.commit()
        conn.close()
        return True
    except sqlite3.Error:
        return False


# --- Kar / Zarar ---

def kar_detay_periyot(baslangic: str, bitis: str, odeme_yontemi: str = None) -> list:
    """Belirtilen tarih aralığında ürün + beden + renk bazlı kar. baslangic/bitis: YYYY-MM-DD"""
    try:
        conn = get_connection()
        cur = conn.cursor()
        
        query = """
            SELECT u.urun_adi, v.beden, v.renk,
                   SUM(s.miktar) AS satilan_adet,
                   SUM(s.toplam_tutar) AS ciro,
                   SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS maliyet,
                   SUM(s.toplam_tutar) - SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS kar,
                   MAX(s.tarih) as son_satis_tarihi
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            JOIN Urunler u ON v.urun_id = u.id
            WHERE date(s.tarih) >= ? AND date(s.tarih) <= ?
        """
        
        params = [baslangic, bitis]
        if odeme_yontemi and odeme_yontemi != "Toplam":
            query += " AND s.odeme_yontemi = ?"
            params.append(odeme_yontemi)
        
        query += """
            GROUP BY u.id, v.beden, v.renk
            ORDER BY kar DESC
        """
        
        cur.execute(query, params)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def toplam_kar_periyot(baslangic: str, bitis: str) -> float:
    """Belirtilen tarih aralığında toplam kar."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT COALESCE(SUM(s.toplam_tutar - s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)), 0) AS kar
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            WHERE date(s.tarih) >= ? AND date(s.tarih) <= ?
        """, (baslangic, bitis))
        row = cur.fetchone()
        conn.close()
        return float(row[0]) if row else 0.0
    except sqlite3.Error:
        return 0.0


# --- Giderler ---

def gider_ekle(tarih: str, tutar: float, aciklama: str = "") -> bool:
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("INSERT INTO Giderler (tarih, tutar, aciklama) VALUES (?, ?, ?)", (tarih, tutar, aciklama or ""))
        conn.commit()
        conn.close()
        return True
    except sqlite3.Error:
        return False


def giderler_gunluk(gun: str) -> float:
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT COALESCE(SUM(tutar), 0) FROM Giderler WHERE tarih = ?", (gun,))
        val = cur.fetchone()[0]
        conn.close()
        return float(val)
    except sqlite3.Error:
        return 0.0


# --- Günlük özet (brüt, maliyet, net) - raporlar için ---

def gunluk_ozet_periyot(baslangic: str, bitis: str, odeme_yontemi: str = None) -> dict:
    """Belirtilen tarih aralığında toplam brüt, toplam masraf ve net hesaplar. baslangic/bitis: YYYY-MM-DD"""
    try:
        conn = get_connection()
        cur = conn.cursor()
        
        # Brüt (Total revenue / CİRO)
        brut_query = """
            SELECT COALESCE(SUM(toplam_tutar), 0) AS brut
            FROM Satislar
            WHERE date(tarih) >= ? AND date(tarih) <= ?
        """
        brut_params = [baslangic, bitis]
        if odeme_yontemi and odeme_yontemi != "Toplam":
            brut_query += " AND odeme_yontemi = ?"
            brut_params.append(odeme_yontemi)
        
        cur.execute(brut_query, brut_params)
        brut = float(cur.fetchone()[0])
        
        # SATILAN ürünlerin maliyeti (Sadece satılanlar)
        # Ürün alışı masraf değil, sadece satılanların maliyeti cirodan düşülecek
        satilan_maliyet_query = """
            SELECT COALESCE(SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)), 0) AS maliyet
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            WHERE date(s.tarih) >= ? AND date(s.tarih) <= ?
        """
        satilan_maliyet_params = [baslangic, bitis]
        if odeme_yontemi and odeme_yontemi != "Toplam":
            satilan_maliyet_query += " AND s.odeme_yontemi = ?"
            satilan_maliyet_params.append(odeme_yontemi)
        
        cur.execute(satilan_maliyet_query, satilan_maliyet_params)
        satilan_urun_maliyeti = float(cur.fetchone()[0])
        
        # Genel giderler (Sadece Giderler tablosundan - Kargo, Elektrik, vs.)
        cur.execute("""
            SELECT COALESCE(SUM(tutar), 0) AS toplam
            FROM Giderler
            WHERE tarih >= ? AND tarih <= ?
        """, (baslangic, bitis))
        genel_gider = float(cur.fetchone()[0])
        
        # Stok girişi bilgisi (sadece bilgi amaçlı, masraf DEĞİL)
        cur.execute("""
            SELECT COALESCE(SUM(miktar * birim_maliyet), 0) AS maliyet
            FROM StokGirisleri
            WHERE date(tarih) >= ? AND date(tarih) <= ?
        """, (baslangic, bitis))
        stok_girisi_toplam = float(cur.fetchone()[0])
        
        conn.close()
        
        # Satılan ürünlerin toplam karı:
        # Her ürün için (satış fiyatı - alış fiyatı) × satılan miktar
        # Bu değer zaten satilan_urun_maliyeti olarak hesaplandı (SUM(miktar * alis_fiyati))
        # Net = Ciro - Satılan Ürün Maliyeti = Toplam Ürün Karı
        
        toplam_alis_maliyeti = stok_girisi_toplam # O dönem alınan malların maliyeti
        toplam_masraf = genel_gider + toplam_alis_maliyeti
        
        # Net Kar = Satılan ürünlerin toplam karı
        net = brut - satilan_urun_maliyeti
        
        return {
            "brut": brut,  # CİRO
            "satilan_urun_maliyeti": satilan_urun_maliyeti,  # Bilgi amaçlı
            "stok_girisi_maliyeti": stok_girisi_toplam,      # GİDER (Ürün Alışı)
            "genel_gider": genel_gider,                      # GİDER (Manuel)
            "toplam_masraf": toplam_masraf,                  # Toplam Gider
            "brut_kar": brut,                                # Nakit akışında brüt kar direkt ciro olabilir veya brut-alis denebilir ama karışıklık olmasın diye ciroyu dönüyoruz
            "net": net,                                      # KASA (Ciro - Giderler - Alışlar)
        }
    except sqlite3.Error:
        return {
            "brut": 0.0,
            "satilan_urun_maliyeti": 0.0,
            "stok_girisi_maliyeti": 0.0,
            "genel_gider": 0.0,
            "toplam_masraf": 0.0,
            "brut_kar": 0.0,
            "net": 0.0,
        }


def gunluk_ozet(gun_sayisi: int = 30) -> list:
    """Son N günün günlük özeti."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        
        # Günlük satışlar (CİRO)
        cur.execute("""
            SELECT date(tarih) AS gun, SUM(toplam_tutar) AS brut
            FROM Satislar
            WHERE date(tarih) >= date('now', ?)
            GROUP BY date(tarih)
            ORDER BY gun
        """, (f"-{gun_sayisi} days",))
        brut_map = {row["gun"]: float(row["brut"]) for row in cur.fetchall()}

        # Günlük SATILAN ürünlerin maliyeti (sadece satılanlar)
        cur.execute("""
            SELECT date(s.tarih) AS gun, SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS maliyet
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            WHERE date(s.tarih) >= date('now', ?)
            GROUP BY date(s.tarih)
            ORDER BY gun
        """, (f"-{gun_sayisi} days",))
        satilan_maliyet_map = {row["gun"]: float(row["maliyet"]) for row in cur.fetchall()}

        # Günlük stok girişleri (bilgi amaçlı, masraf DEĞİL)
        cur.execute("""
            SELECT date(tarih) AS gun, SUM(miktar * birim_maliyet) AS maliyet
            FROM StokGirisleri
            WHERE date(tarih) >= date('now', ?)
            GROUP BY date(tarih)
            ORDER BY gun
        """, (f"-{gun_sayisi} days",))
        stok_girisi_map = {row["gun"]: float(row["maliyet"]) for row in cur.fetchall()}

        # Günlük genel giderler
        cur.execute("""
            SELECT tarih AS gun, SUM(tutar) AS toplam
            FROM Giderler
            WHERE tarih >= date('now', ?)
            GROUP BY tarih
            ORDER BY gun
        """, (f"-{gun_sayisi} days",))
        genel_gider_map = {row["gun"]: float(row["toplam"]) for row in cur.fetchall()}

        conn.close()

        from datetime import timedelta
        result = []
        for i in range(gun_sayisi - 1, -1, -1):
            gun = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            brut = brut_map.get(gun, 0.0)
            satilan_maliyet = satilan_maliyet_map.get(gun, 0.0)
            stok_girisi = stok_girisi_map.get(gun, 0.0)
            genel_gider = genel_gider_map.get(gun, 0.0)
            
            # YENİ HESAPLAMA (Cash Basis)
            # Net = Ciro - (Genel Gider + Stok Alışları)
            toplam_masraf = genel_gider + stok_girisi
            net = brut - toplam_masraf
            
            result.append({
                "gun": gun,
                "brut": brut,
                "satilan_urun_maliyeti": satilan_maliyet,
                "stok_girisi_maliyeti": stok_girisi,
                "genel_gider": genel_gider,
                "toplam_masraf": toplam_masraf,
                "brut_kar": brut,  # Grafik için brüt=ciro
                "net": net,
            })
        return result
    except sqlite3.Error:
        return []


# --- Detaylı Ürün Analizi (Yeni Özellik) ---

def urun_satis_ozeti_periyot(baslangic: str, bitis: str, odeme_yontemi: str = None) -> list:
    """Belirtilen tarih aralığında ürün bazlı (ana ürün) satış özeti."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        
        query = """
            SELECT u.urun_adi,
                   SUM(s.miktar) AS satilan_adet,
                   SUM(s.toplam_tutar) AS ciro,
                   SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS maliyet,
                   SUM(s.toplam_tutar) - SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS kar
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            JOIN Urunler u ON v.urun_id = u.id
            WHERE date(s.tarih) >= ? AND date(s.tarih) <= ?
        """
        
        params = [baslangic, bitis]
        if odeme_yontemi and odeme_yontemi != "Toplam":
            query += " AND s.odeme_yontemi = ?"
            params.append(odeme_yontemi)
        
        query += """
            GROUP BY u.urun_adi
            ORDER BY kar DESC
        """
        
        cur.execute(query, params)
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def urun_detay_analiz(urun_adi: str, baslangic: str, bitis: str, odeme_yontemi: str = None) -> dict:
    """
    Belirli bir ürün için varyant detayları ve günlük satış verisi döndürür.
    Döndürür: {
      'varyantlar': [{beden, renk, adet, ciro, kar}, ...],
      'gunluk': [{tarih, adet, ciro, kar}, ...]
    }
    """
    try:
        conn = get_connection()
        cur = conn.cursor()
        
        # Varyant bazlı döküm
        varyant_query = """
            SELECT v.beden, v.renk,
                   SUM(s.miktar) AS satilan_adet,
                   SUM(s.toplam_tutar) AS ciro,
                   SUM(s.toplam_tutar) - SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS kar
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            JOIN Urunler u ON v.urun_id = u.id
            WHERE u.urun_adi = ? AND date(s.tarih) >= ? AND date(s.tarih) <= ?
        """
        varyant_params = [urun_adi, baslangic, bitis]
        if odeme_yontemi and odeme_yontemi != "Toplam":
            varyant_query += " AND s.odeme_yontemi = ?"
            varyant_params.append(odeme_yontemi)
        varyant_query += """
            GROUP BY v.beden, v.renk
            ORDER BY kar DESC
        """
        
        cur.execute(varyant_query, varyant_params)
        varyantlar = [dict(r) for r in cur.fetchall()]

        # Günlük satış trendi (grafik için)
        gunluk_query = """
            SELECT date(s.tarih) as gun,
                   SUM(s.miktar) AS adet,
                   SUM(s.toplam_tutar) AS ciro,
                   SUM(s.toplam_tutar) - SUM(s.miktar * COALESCE(s.alis_fiyati, v.alis_fiyati)) AS kar
            FROM Satislar s
            JOIN UrunVaryantlari v ON s.varyant_id = v.id
            JOIN Urunler u ON v.urun_id = u.id
            WHERE u.urun_adi = ? AND date(s.tarih) >= ? AND date(s.tarih) <= ?
        """
        gunluk_params = [urun_adi, baslangic, bitis]
        if odeme_yontemi and odeme_yontemi != "Toplam":
            gunluk_query += " AND s.odeme_yontemi = ?"
            gunluk_params.append(odeme_yontemi)
        gunluk_query += """
            GROUP BY date(s.tarih)
            ORDER BY gun
        """
        
        cur.execute(gunluk_query, gunluk_params)
        gunluk = [dict(r) for r in cur.fetchall()]
        
        conn.close()
        return {"varyantlar": varyantlar, "gunluk": gunluk}
    except sqlite3.Error:
        return {"varyantlar": [], "gunluk": []}


def stok_girisleri_detay_periyot(baslangic: str, bitis: str) -> list:
    """Belirtilen tarih aralığında yapılan stok girişleri (alışlar)."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT u.urun_adi, v.beden, v.renk,
                   g.miktar, g.birim_maliyet, (g.miktar * g.birim_maliyet) as toplam_maliyet,
                   g.tarih
            FROM StokGirisleri g
            JOIN UrunVaryantlari v ON g.varyant_id = v.id
            JOIN Urunler u ON v.urun_id = u.id
            WHERE date(g.tarih) >= ? AND date(g.tarih) <= ?
            ORDER BY g.tarih DESC
        """, (baslangic, bitis))
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def tum_renkler() -> list:
    """Sistemdeki kayıtlı tüm tekil renkleri döndürür ( alfabetik )."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT renk FROM UrunVaryantlari WHERE aktif = 1 AND renk != '' ORDER BY renk")
        rows = cur.fetchall()
        conn.close()
        return [r[0] for r in rows]
    except sqlite3.Error:
        return []



def urun_alis_detay(urun_adi: str, baslangic: str, bitis: str) -> list:
    """Belirli bir ürünün alış detaylarını (stok girişleri) döndürür."""
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT v.beden, v.renk, g.miktar, g.birim_maliyet, 
                   (g.miktar * g.birim_maliyet) as toplam_maliyet,
                   g.tarih
            FROM StokGirisleri g
            JOIN UrunVaryantlari v ON g.varyant_id = v.id
            JOIN Urunler u ON v.urun_id = u.id
            WHERE u.urun_adi = ? AND date(g.tarih) >= ? AND date(g.tarih) <= ?
            ORDER BY g.tarih DESC
        """, (urun_adi, baslangic, bitis))
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []
