# CLAUDE.md

Sistem task sederhana dalam Python: user mengirim task (dictionary), kuota dicek, lalu task dijalankan sesuai jadwal.

## Struktur

- `task_system/models.py`: `Task`, `TaskStatus`, validasi `Task.from_dict`.
- `task_system/users.py`: `UserManager`, kuota task aktif per user.
- `task_system/actions.py`: `Action` (abstract), aksi bawaan, `ActionRegistry`.
- `task_system/executor.py`: `TaskExecutor`, menjalankan satu task dan mencatat log.
- `task_system/scheduler.py`: `Scheduler`, antrean berdasarkan `run_at`.
- `task_system/loader.py`: membaca user dan task dari JSON, termasuk `delay_seconds`.
- `main.py`: program utama, membaca `input.json` atau file lain dari argumen.

## Aturan desain

- Aksi baru: buat subclass `Action`, lalu daftarkan ke `ActionRegistry`. Jangan ubah executor.
- Hanya `Scheduler` yang memakai dan mengembalikan kuota. Kuota dihitung dari task aktif, termasuk yang masih menunggu jadwal.
- Kegagalan aksi disimpan di `task.error`, tidak dilempar keluar dari executor.
- Jangan tulis nilai `params` ke log, karena bisa berisi data rahasia.
- Semua waktu memakai zona waktu. Waktu tanpa zona dianggap waktu lokal.
- Data hanya di memori. `Scheduler` tidak thread-safe.
- Ada dua mode dengan antrean yang sama: `run_until_empty` (satu per satu) dan `run_until_empty_async` (bersamaan, dibatasi `max_concurrent`).
- Di mode async, `Action.run` dijalankan di thread terpisah kecuali aksi menimpa `run_async`. Jadi `run` harus thread-safe dan tidak boleh memanggil `Scheduler`.

## Environment

- Python 3.13, virtualenv di `.venv/` (dibuat dengan `python3 -m venv`, dikelola dengan pip).
- Selalu pakai Python dari `.venv`, jangan `pip install` ke Python sistem.
- Kode hanya memakai pustaka standar; pytest dipakai untuk test. Saat menambah paket pertama, buat `requirements.txt` dan perbarui setiap kali dependensi berubah.

## Perintah

```bash
.venv/bin/python main.py [file.json]         # jalankan, bawaan input.json
.venv/bin/python main.py --async [file.json] # jalankan task bersamaan
.venv/bin/python -m pip install <paket>      # pasang paket
.venv/bin/python -m pytest                   # semua test
.venv/bin/python -m pytest tests/test_x.py::test_y # satu test
```

## Konvensi

- Test memakai pytest, dengan nama file `tests/test_*.py`.
- Jalankan test setelah mengubah kode, sebelum menyatakan pekerjaan selesai.
- Jangan simpan password, token, atau API key di kode. Pakai environment variable atau `.env`.
- Jangan commit `.venv/`, `__pycache__/`, `.pytest_cache/`, dan `.env`.
