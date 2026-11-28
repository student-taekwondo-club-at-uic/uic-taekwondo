"""Xuất web Flask thành file HTML tĩnh trong thư mục _site/ để đưa lên GitHub Pages.
Chạy: python3 xuat_web.py
"""
import json
import os
import shutil
import sys

from markupsafe import Markup
from werkzeug.routing import BuildError

import app as web

THU_MUC_RA = "_site"

# Trên GitHub, web nằm ở ten.github.io/<tên repo>/ nên mọi link phải có thêm /<tên repo>
repo = os.environ.get("GITHUB_REPOSITORY", "").split("/")[-1]
GOC = "" if not repo or repo.endswith(".github.io") else "/" + repo
BASE_URL = f"http://localhost{GOC}/"

web.app.testing = True   # để lỗi hiện rõ ra thay vì bị giấu đi
client = web.app.test_client()

# Tự tìm trang trắc nghiệm (trang duy nhất nhận dữ liệu gửi lên) và file kết quả
trang_quiz = next((r for r in web.app.url_map.iter_rules() if "POST" in r.methods), None)
file_ket_qua = next((f for f in ("result.html", "ket_qua.html")
                     if os.path.exists(os.path.join(web.app.template_folder, f))), None)


def bao_loi(trang, loi):
    if isinstance(loi, BuildError):
        ten_ham = sorted(r.endpoint for r in web.app.url_map.iter_rules() if r.endpoint != "static")
        print(f"\n❌ Lỗi khi xuất trang {trang}:")
        print(f"   Có file .html đang gọi url_for('{loi.endpoint}'), nhưng app.py không có hàm tên đó.")
        print(f"   Các tên hàm đúng hiện có: {', '.join(ten_ham)}")
        print(f"   👉 Trong VS Code nhấn Command + Shift + F, tìm '{loi.endpoint}' trong thư mục templates rồi sửa lại.")
    else:
        print(f"\n❌ Lỗi khi xuất trang {trang}: {type(loi).__name__}: {loi}")
    sys.exit(1)


da_xuat = []   # các trang đã xuất, để làm sitemap cho Google


def ghi(duong_dan, html):
    da_xuat.append(duong_dan)
    thu_muc = os.path.join(THU_MUC_RA, duong_dan.strip("/"))
    os.makedirs(thu_muc, exist_ok=True)
    with open(os.path.join(thu_muc, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("  ✓", duong_dan)


def chen_truoc_body(html, doan):
    return html.replace("</body>", doan + "\n</body>", 1)


shutil.rmtree(THU_MUC_RA, ignore_errors=True)
shutil.copytree(web.app.static_folder, os.path.join(THU_MUC_RA, "static"))

# 1. Mọi trang bình thường
for rule in web.app.url_map.iter_rules():
    if rule.endpoint == "static" or rule.arguments or "GET" not in rule.methods:
        continue
    try:
        html = client.get(rule.rule, base_url=BASE_URL).get_data(as_text=True)
    except Exception as loi:
        bao_loi(rule.rule, loi)

    # 2. Trang trắc nghiệm: chấm điểm bằng JavaScript thay cho Python
    if rule is trang_quiz:
        diem = [[[dk, q] for _, dk, q in cau["lua_chon"]] for cau in web.CAU_HOI]
        html = chen_truoc_body(html, f"""<script>
  const DIEM = {json.dumps(diem)};
  document.querySelector("form.quiz").addEventListener("submit", e => {{
    e.preventDefault();
    let dk = 0, q = 0;
    for (let i = 0; i < DIEM.length; i++) {{
      const chon = document.querySelector(`input[name="cau${{i}}"]:checked`);
      if (!chon) {{ alert("Please answer every question!"); return; }}
      dk += DIEM[i][chon.value][0];
      q += DIEM[i][chon.value][1];
    }}
    const loai = dk - q >= 3 ? "dk" : q - dk >= 3 ? "q" : "ca_hai";
    location.href = "{GOC}/result/" + loai + "/?dk=" + dk + "&q=" + q;
  }});
</script>""")
    ghi(rule.rule, html)

# 3. Ba trang kết quả trắc nghiệm, điểm được điền vào bằng JavaScript
if trang_quiz and file_ket_qua:
    for loai, kq in web.KET_QUA.items():
        try:
            with web.app.test_request_context(trang_quiz.rule, base_url=BASE_URL):
                html = web.render_template(file_ket_qua, kq=kq,
                                           dk=Markup('<span id="diem-dk">0</span>'),
                                           q=Markup('<span id="diem-q">0</span>'))
        except Exception as loi:
            bao_loi(f"/result/{loai}/", loi)
        html = chen_truoc_body(html, """<script>
  const p = new URLSearchParams(location.search);
  document.getElementById("diem-dk").textContent = p.get("dk") || 0;
  document.getElementById("diem-q").textContent = p.get("q") || 0;
</script>""")
        ghi(f"/result/{loai}/", html)
else:
    print("⚠️  Không tìm thấy trang trắc nghiệm hoặc file result.html, bỏ qua phần kết quả trắc nghiệm.")

# 4. sitemap.xml: danh sách trang để Google tìm thấy web
chu = os.environ.get("GITHUB_REPOSITORY", "").split("/")[0].lower()
if chu:
    goc_web = f"https://{chu}.github.io{GOC}"
    cac_dong = "".join(f"  <url><loc>{goc_web}{'/' + d.strip('/') + '/' if d.strip('/') else '/'}</loc></url>\n"
                       for d in da_xuat if not d.startswith("/result/"))
    with open(os.path.join(THU_MUC_RA, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + cac_dong + '</urlset>\n')
    print(f"  ✓ sitemap.xml  ->  {goc_web}/sitemap.xml")

print(f"\nXong! Web tĩnh nằm trong thư mục {THU_MUC_RA}/")
