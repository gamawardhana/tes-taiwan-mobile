# Task System

Program Python untuk menjalankan task milik beberapa user sesuai jadwal. Setiap user punya kuota, dan semua proses dicatat di log. User dan task ditulis di file JSON, jadi tidak perlu mengubah kode.

## Persiapan

Program dibuat dan dites dengan Python 3.13, dan tidak butuh paket tambahan. pytest hanya diperlukan untuk menjalankan test.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install pytest
```

Di Windows, ganti `.venv/bin/python` dengan `.venv\Scripts\python`.

## Menjalankan

```bash
.venv/bin/python main.py                    # memakai input.json
.venv/bin/python main.py file_lain.json     # memakai file lain
.venv/bin/python main.py --async            # task dijalankan bersamaan
```

Setelah semua task selesai, muncul ringkasan seperti ini:

```
Ringkasan:
  budi  print  success  Halo sekarang
  budi  sum    success  6
  ani   wait   failed   ActionError: Parameter 'seconds' harus berupa angka minimal 0
  budi  print  success  Halo nanti
Ditolak: 1
  Task ke-5: User 'ani' sudah mencapai kuota 1 task aktif
```

`input.json` bawaan memang berisi satu task yang gagal dan satu yang ditolak sebagai contoh, jadi pesan `ERROR` di log itu normal.

## Menulis file input

```json
{
  "users": [
    {"id": "citra", "max_active_tasks": 2}
  ],
  "tasks": [
    {"user_id": "citra", "action": "print", "params": {"message": "Hai"}},
    {"user_id": "citra", "action": "sum", "params": {"numbers": [10, 20]}, "delay_seconds": 3}
  ]
}
```

### `users`

| Field | Wajib | Keterangan |
|---|---|---|
| `id` | Ya | Nama unik user |
| `max_active_tasks` | Tidak | Kuota: jumlah maksimal task aktif, bawaannya 5 |

Task yang masih menunggu jadwal ikut dihitung dalam kuota. Kuota kembali setelah task selesai atau gagal.

### `tasks`

| Field | Wajib | Keterangan |
|---|---|---|
| `user_id` | Ya | Harus ada di `users` |
| `action` | Ya | Jenis aksi, lihat tabel di bawah |
| `params` | Tergantung aksi | Parameter untuk aksi |
| `delay_seconds` | Tidak | Jalankan sekian detik dari sekarang |
| `run_at` | Tidak | Jalankan pada waktu tertentu, misalnya `"2027-01-01T08:00:00"` |

Pakai salah satu saja: `delay_seconds` atau `run_at`. Tanpa keduanya, task langsung siap dijalankan. `run_at` tanpa zona waktu dianggap waktu lokal komputer.

### Aksi yang tersedia

| `action` | `params` | Fungsi |
|---|---|---|
| `print` | `{"message": "teks"}` | Mencetak teks |
| `wait` | `{"seconds": 2}` | Menunggu sekian detik |
| `sum` | `{"numbers": [1, 2, 3]}` | Menjumlahkan angka |

### Kalau ada yang salah

- **Task tidak valid atau kuota habis:** task itu ditolak dan alasannya muncul di ringkasan. Task lain tetap berjalan.
- **Task gagal saat dijalankan:** statusnya `failed` dan task lain tetap berjalan.
- **Data user salah atau JSON rusak:** program berhenti dengan pesan error.

## Mode biasa dan async

Mode biasa menjalankan task satu per satu. Mode `--async` menjalankan maksimal 10 task bersamaan, sehingga lebih cepat jika banyak task yang menunggu. Urutan ringkasannya mengikuti task yang selesai lebih dulu.

Untuk melihat bedanya:

```bash
time .venv/bin/python main.py input_async.json          # sekitar 6 detik
time .venv/bin/python main.py --async input_async.json  # sekitar 2 detik
```

## Menambah aksi baru

1. Buat class turunan `Action` di `main.py`:

   ```python
   class UpperAction(Action):
       name = "upper"

       def run(self, params):
           if "text" not in params:
               raise ActionError("Parameter 'text' wajib diisi")
           return params["text"].upper()
   ```

2. Daftarkan di fungsi `main()`, di bawah `registry.register(SumAction())`:

   ```python
   registry.register(UpperAction())
   ```

3. Pakai di file input:

   ```json
   {"user_id": "citra", "action": "upper", "params": {"text": "halo"}}
   ```

Aksi ini juga langsung bisa dipakai dengan `--async`. Di mode itu `run` berjalan di thread terpisah, jadi jangan mengubah data bersama di dalamnya. Kalau aksi punya cara async sendiri, tulis di method `run_async`.

## Menjalankan test

```bash
.venv/bin/python -m pytest
```

## Struktur project

```
main.py              program utama
input.json           contoh input
input_async.json     contoh untuk membandingkan mode async
task_system/
  models.py          data task dan statusnya
  users.py           user dan kuota
  actions.py         jenis aksi
  executor.py        menjalankan task dan mencatat log
  scheduler.py       antrean dan jadwal
  loader.py          membaca file JSON
tests/               test otomatis
```

## Batasan

Data hanya disimpan di memori. Kalau program ditutup, task yang belum berjalan dan hasilnya hilang.
