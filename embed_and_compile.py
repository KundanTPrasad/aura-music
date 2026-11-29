import base64
import os

def to_base64_img(path, mime="image/png"):
    if not os.path.exists(path):
        print(f"Warning: {path} not found")
        return ""
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode('utf-8')
    return f"data:{mime};base64,{data}"

def main():
    print("Reading HTML template...")
    with open("AURA_Minor_Project_Report.html", "r", encoding="utf-8") as f:
        html = f.read()

    rgpv_b64 = to_base64_img("report_assets/sample_p1_0.png", "image/png")
    lnct_b64 = to_base64_img("report_assets/sample_p1_1.png", "image/png")

    img_desktop = to_base64_img("report_assets/media_1795448657903_252f8d68.png", "image/png")
    img_player = to_base64_img("report_assets/media_1795461124502_164f7f93.png", "image/png")
    img_charts = to_base64_img("report_assets/media_1794137456411_1cd78e94.png", "image/png")

    img_mob_home = to_base64_img("report_assets/media_1795458164498_842662f8.png", "image/png")
    img_mob_scrub = to_base64_img("report_assets/media_1795457663962_38a66f12.png", "image/png")
    img_mob_view = to_base64_img("report_assets/media_1795452914823_1b3ce572.jpg", "image/jpeg")

    rgpv_tag = f'<img src="{rgpv_b64}" style="height:21mm; width:auto; object-fit:contain;" alt="RGPV Bhopal Logo">'
    lnct_tag = f'<img src="{lnct_b64}" style="height:21mm; width:auto; object-fit:contain;" alt="LNCT Bhopal Logo">'

    replacements = {
        "{{LOGO_RGPV}}": rgpv_tag,
        "{{LOGO_LNCT}}": lnct_tag,
        "{{IMG_DESKTOP_HOME}}": img_desktop,
        "{{IMG_PLAYER_DOCK}}": img_player,
        "{{IMG_CHARTS_VIEW}}": img_charts,
        "{{IMG_MOBILE_HOME}}": img_mob_home,
        "{{IMG_MOBILE_SCRUB}}": img_mob_scrub,
        "{{IMG_MOBILE_VIEW}}": img_mob_view
    }

    for k, v in replacements.items():
        if k in html:
            html = html.replace(k, v)
            print(f"Replaced {k}")
        else:
            print(f"Placeholder {k} not found!")

    output_path = "AURA_Minor_Project_Report_Compiled.html"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Successfully compiled {output_path} ({os.path.getsize(output_path)} bytes)")

if __name__ == "__main__":
    main()
