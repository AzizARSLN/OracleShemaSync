# Oracle Schema Sync

İki Oracle veritabanı arasındaki şema farklarını çıkarıp eksik tablo ve kolonları hedef şemada tamamlayan küçük bir Python aracı.

![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Oracle](https://img.shields.io/badge/oracle-11g%2B-orange)

## Neden var

Sürüm yükseltmesi, test ortamı kurulumu veya şema taşıma işlerinde "kaynakta var, hedefte yok" durumunu elle takip etmek hem yorucu hem de hataya açık. Bu araç iki şemayı karşılaştırıp eksikleri uygulanabilir DDL olarak önünüze koyar; hedefte siz onay vermeden hiçbir değişiklik yapmaz.

## Yaptığı işler

- Kaynak ve hedefteki tablo listelerini karşılaştırır
- Hedefte olmayan tabloların DDL'ini kaynaktan `DBMS_METADATA.GET_DDL` ile çeker
- Bu tablolara ait bağımsız (PK/UK dışı) index'leri de oluşturur
- Ortak tablolarda eksik kolonları tespit edip `ALTER TABLE ... ADD` üretir
- Kolon tip farklarını raporlar, tip değiştirme işlemi yapmaz
- Uygulama öncesi `output/` altına çalıştırılabilir `.sql` ve okunabilir `.md` rapor bırakır

Tablo silmez, kolon düşürmez, tip değiştirmez. Sadece eksikleri ekler.

## Gereksinimler

- Python 3.9 veya üzeri
- Her iki veritabanına ağ erişimi ve okuma yetkisi olan bir Oracle kullanıcısı
- Hedefte DDL uygulanacak kullanıcı için `CREATE TABLE` / `ALTER TABLE` yetkisi
- Oracle 11g ve öncesi için Oracle Instant Client (bkz. `ORA_CLIENT_LIB_DIR`)

## Kurulum

Windows'ta:

```
kur.bat
```

Elle kurmak isterseniz:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Yapılandırma

`.env.example` dosyasını `.env` olarak kopyalayıp doldurun. `.env` sürüm kontrolüne dahil edilmez.

| Alan | Açıklama |
| --- | --- |
| `SRC_HOST` / `SRC_PORT` / `SRC_SERVICE` | Kaynak veritabanı bağlantı bilgileri |
| `SRC_USER` / `SRC_PASSWORD` | Kaynak kullanıcı |
| `SRC_OWNER` | Karşılaştırılacak şema (boş bırakılırsa `SRC_USER` kullanılır) |
| `TGT_HOST` / `TGT_PORT` / `TGT_SERVICE` | Hedef veritabanı bağlantı bilgileri |
| `TGT_USER` / `TGT_PASSWORD` | Hedef kullanıcı |
| `TGT_OWNER` | Hedef şema |
| `OUTPUT_DIR` / `LOG_DIR` | Rapor ve log dizinleri (varsayılan `output`, `logs`) |
| `LOG_LEVEL` | `INFO`, `WARNING`, `DEBUG` vb. |
| `ORA_CLIENT_LIB_DIR` | Oracle 11g ve öncesi için Instant Client dizini (opsiyonel, thick mode) |

## Kullanım

Varsayılan mod sadece rapor üretir, veritabanına dokunmaz:

```
python main.py plan
```

Farkları hedefte uygulamak için (uygulamadan önce `UYGULA` yazmanızı ister):

```
python main.py apply
```

Onay sormadan uygulamak için:

```
python main.py apply --yes
```

Şema adını geçici olarak değiştirmek için:

```
python main.py plan --owner BASKA_SEMA
```

## Çıktılar

- `output/plan_YYYYMMDD_HHMMSS.sql` — hedefte çalıştırılabilecek DDL betiği (SQL*Plus/DBeaver ile de açılabilir)
- `output/plan_YYYYMMDD_HHMMSS.md` — özet, yeni tablolar, eklenecek kolonlar, tip farkları ve sadece hedefte olan tablolar
- `logs/sync_YYYYMMDD_HHMMSS.log` — tüm işlem kaydı (hata veren ifadeler tek tek loglanır)

## Dosya düzeni

| Dosya | İşi |
| --- | --- |
| `main.py` | Giriş noktası, `plan` / `apply` komutları, DDL uygulama döngüsü |
| `config.py` | `.env` okuma ve yapılandırma nesneleri |
| `db.py` | Bağlantı yönetimi, gerekirse thick mode geçişi |
| `metadata.py` | Veri sözlüğü sorguları, `DBMS_METADATA` ile DDL üretimi |
| `ddl.py` | Kolon tipi metni ve `ALTER TABLE ADD` üretimi |
| `compare.py` | Karşılaştırma mantığı ve uygulama planı |
| `report.py` | `.sql` ve `.md` raporlarının yazılması |
| `logger.py` | Konsol + dosya log yapılandırması |

## Uygulama sırasında dikkat edilenler

- Geri dönüşüm kutusu (`BIN$`), materialized view log (`MLOG$`), refresh (`RUPD$`) tabloları ve materialized view konteynerleri listeye alınmaz
- IOT overflow / mapping tabloları hariç tutulur
- Üretilen DDL'den `TABLESPACE`, `STORAGE` ve segment öznitelikleri çıkarılır; hedefte bu tablespace'ler olmayabilir
- PK/UK constraint'leri tablo DDL'i içinde gelir, ayrıca üretilmez
- Aynı şemada zaten var olan tablolar tekrar oluşturulmaya çalışılmaz

## Bilinen sınırlar

- Kolon tip farkları raporlanır ama otomatik uygulanmaz (veri kaybı riski nedeniyle bilinçli tercih)
- Sequence, trigger, procedure, function, view, synonym gibi diğer nesne tipleri kapsam dışıdır
- Uzun süren işlemlerde hedef tarafta `COMMIT` gerekmez, DDL zaten otomatik commit edilir
- Çok büyük şemalarda rapor dosyaları birkaç MB olabilir

## Lisans

MIT — bkz. [LICENSE](LICENSE)
