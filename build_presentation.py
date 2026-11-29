import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE


def add_run(p, text=''):
    r = p.add_run()
    if text:
        r.text = text
    return r

# Color Constants
BG_DARK = RGBColor(0x0D, 0x11, 0x17)      # #0D1117 deep dark
CARD_BG = RGBColor(0x16, 0x1B, 0x22)      # #161B22 card background
CARD_BORDER = RGBColor(0x30, 0x36, 0x3D)  # #30363D border
CYAN_ACCENT = RGBColor(0x00, 0xF2, 0xFE)  # #00F2FE bright cyan
BLUE_ACCENT = RGBColor(0x4F, 0xAC, 0xFE)  # #4FACFE light blue
ORANGE_ACCENT = RGBColor(0xFF, 0x98, 0x00)# #FF9800 amber
GREEN_ACCENT = RGBColor(0x00, 0xE6, 0x76) # #00E676 neon green
TEXT_WHITE = RGBColor(0xF0, 0xF6, 0xFC)   # #F0F6FC pure text
TEXT_MUTED = RGBColor(0x8B, 0x94, 0x9E)   # #8B949E muted text

def set_slide_background(slide):
    # Add a full screen rectangle with dark background
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG_DARK
    bg.line.fill.background() # no border
    return bg

def add_header(slide, title_text, category="AURA MUSIC // MINOR PROJECT"):
    # Category tag
    tb_cat = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.7), Inches(0.4))
    tf_cat = tb_cat.text_frame
    tf_cat.word_wrap = True
    p_cat = tf_cat.paragraphs[0]
    p_cat.text = category.upper()
    p_cat.font.name = "Calibri"
    p_cat.font.size = Pt(11)
    p_cat.font.bold = True
    p_cat.font.color.rgb = CYAN_ACCENT
    
    # Title text
    tb_title = slide.shapes.add_textbox(Inches(0.8), Inches(0.7), Inches(11.7), Inches(0.8))
    tf_title = tb_title.text_frame
    tf_title.word_wrap = True
    p_title = tf_title.paragraphs[0]
    p_title.text = title_text
    p_title.font.name = "Calibri"
    p_title.font.size = Pt(24)
    p_title.font.bold = True
    p_title.font.color.rgb = TEXT_WHITE

def add_card(slide, left, top, width, height, title="", subtitle="", fill_color=CARD_BG, border_color=CARD_BORDER):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = fill_color
    if border_color:
        card.line.color.rgb = border_color
        card.line.width = Pt(1.2)
    else:
        card.line.fill.background()
        
    if title:
        tb = slide.shapes.add_textbox(Inches(left + 0.2), Inches(top + 0.15), Inches(width - 0.4), Inches(0.5))
        p = tb.text_frame.paragraphs[0]
        p.text = title
        p.font.name = "Calibri"
        p.font.size = Pt(14)
        p.font.bold = True
        p.font.color.rgb = CYAN_ACCENT
        
    return card

def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # ==========================================
    # SLIDE 1: TITLE SLIDE
    # ==========================================
    s1 = prs.slides.add_slide(blank_layout)
    set_slide_background(s1)
    
    # Logos
    if os.path.exists("report_assets/sample_p1_0.png"):
        s1.shapes.add_picture("report_assets/sample_p1_0.png", Inches(0.8), Inches(0.6), height=Inches(1.1))
    if os.path.exists("report_assets/sample_p1_1.png"):
        s1.shapes.add_picture("report_assets/sample_p1_1.png", Inches(11.3), Inches(0.6), height=Inches(1.1))

    # University & College Header
    tb_coll = s1.shapes.add_textbox(Inches(2.2), Inches(0.6), Inches(8.9), Inches(1.1))
    p = tb_coll.text_frame.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    p.text = "LAKSHMI NARAIN COLLEGE OF TECHNOLOGY, BHOPAL\nRAJIV GANDHI PROUDYOGIKI VISHWAVIDYALAYA (RGPV)"
    p.font.name = "Calibri"
    p.font.size = Pt(14)
    p.font.bold = True
    p.font.color.rgb = TEXT_MUTED

    # Project Title Box
    tb_t = s1.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(11.3), Inches(2.2))
    tf_t = tb_t.text_frame
    tf_t.word_wrap = True
    p_t = tf_t.paragraphs[0]
    p_t.alignment = PP_ALIGN.CENTER
    p_t.text = "AURA MUSIC"
    p_t.font.name = "Calibri"
    p_t.font.size = Pt(44)
    p_t.font.bold = True
    p_t.font.color.rgb = CYAN_ACCENT

    p_sub = tf_t.add_paragraph()
    p_sub.alignment = PP_ALIGN.CENTER
    p_sub.text = "A Lightweight, Zero-Storage-Cost Desktop Music Streaming & Recommendation Engine"
    p_sub.font.name = "Calibri"
    p_sub.font.size = Pt(18)
    p_sub.font.bold = True
    p_sub.font.color.rgb = TEXT_WHITE

    p_tag = tf_t.add_paragraph()
    p_tag.alignment = PP_ALIGN.CENTER
    p_tag.text = "Minor Project Presentation | Academic Session: 2025 – 2026"
    p_tag.font.name = "Calibri"
    p_tag.font.size = Pt(13)
    p_tag.font.italic = True
    p_tag.font.color.rgb = BLUE_ACCENT

    # Student & Guide Cards
    add_card(s1, 1.2, 4.6, 5.2, 2.2, title="TEAM MEMBERS (GROUP G-14)")
    tb_s = s1.shapes.add_textbox(Inches(1.4), Inches(5.2), Inches(4.8), Inches(1.5))
    tf_s = tb_s.text_frame
    p1 = tf_s.paragraphs[0]
    p1.text = "• Kundan Prasad (Enrollment: 0103AD221085)"
    p1.font.name = "Calibri"; p1.font.size = Pt(12); p1.font.color.rgb = TEXT_WHITE
    p2 = tf_s.add_paragraph()
    p2.text = "• Team Member 2 (Enrollment: 0103AD221086)"
    p2.font.name = "Calibri"; p2.font.size = Pt(12); p2.font.color.rgb = TEXT_MUTED
    p3 = tf_s.add_paragraph()
    p3.text = "• Team Member 3 (Enrollment: 0103AD221087)"
    p3.font.name = "Calibri"; p3.font.size = Pt(12); p3.font.color.rgb = TEXT_MUTED
    p4 = tf_s.add_paragraph()
    p4.text = "Department of Artificial Intelligence & Data Science, LNCT"
    p4.font.name = "Calibri"; p4.font.size = Pt(11); p4.font.italic = True; p4.font.color.rgb = CYAN_ACCENT

    add_card(s1, 6.9, 4.6, 5.2, 2.2, title="SUPERVISORS & GUIDES")
    tb_g = s1.shapes.add_textbox(Inches(7.1), Inches(5.2), Inches(4.8), Inches(1.5))
    tf_g = tb_g.text_frame
    pg1 = tf_g.paragraphs[0]
    pg1.text = "• Dr. Swagatika Lenka (Associate Professor, Dept. of AIDS)"
    pg1.font.name = "Calibri"; pg1.font.size = Pt(12); pg1.font.color.rgb = TEXT_WHITE
    pg2 = tf_g.add_paragraph()
    pg2.text = "• Prof. Adarsh Raushan (Assistant Professor, Dept. of AIDS)"
    pg2.font.name = "Calibri"; pg2.font.size = Pt(12); pg2.font.color.rgb = TEXT_WHITE
    pg3 = tf_g.add_paragraph()
    pg3.text = "• Dr. Tripti Saxena (Head of Department, AIDS)"
    pg3.font.name = "Calibri"; pg3.font.size = Pt(12); pg3.font.color.rgb = TEXT_MUTED
    pg4 = tf_g.add_paragraph()
    pg4.text = "Lakshmi Narain College of Technology, Bhopal"
    pg4.font.name = "Calibri"; pg4.font.size = Pt(11); pg4.font.italic = True; pg4.font.color.rgb = BLUE_ACCENT

    # ==========================================
    # SLIDE 2: MOTIVATION & PROBLEM STATEMENT
    # ==========================================
    s2 = prs.slides.add_slide(blank_layout)
    set_slide_background(s2)
    add_header(s2, "1. Motivation & Real-World Problem Statement")

    add_card(s2, 0.8, 1.8, 5.6, 5.1, title="PROBLEMS IN COMMERCIAL STREAMING")
    tb = s2.shapes.add_textbox(Inches(1.0), Inches(2.5), Inches(5.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    bullets = [
        ("Aggressive Audio Ads: ", "Platforms like Spotify interrupt free-tier listeners with unskippable ads every 2-3 songs, ruining the musical immersion."),
        ("Subscription Paywalls: ", "Features like ad-free playback, offline downloading, and high bitrate are locked behind recurring INR 120-200/month fees."),
        ("Bandwidth Inefficiency: ", "Services like YouTube Music load full video chunks in the background even when users only demand audio."),
        ("Heavy Web Bundles: ", "Commercial web players load 40+ MB of tracking telemetry scripts, slowing down everyday desktop computers.")
    ]
    for i, (b_title, b_desc) in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, b_title); r1.font.bold = True; r1.font.color.rgb = ORANGE_ACCENT; r1.font.size = Pt(12)
        r2 = add_run(p, b_desc); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(11)

    add_card(s2, 6.9, 1.8, 5.6, 5.1, title="THE DEVELOPER STORAGE BARRIER & AURA's GOAL")
    tb = s2.shapes.add_textbox(Inches(7.1), Inches(2.5), Inches(5.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    goals = [
        ("The High Storage Dilemma: ", "Hosting a standard catalog requires terabytes of cloud disk (AWS S3) and expensive network egress ($0.08/GB), making indie music sites economically impossible."),
        ("AURA's Breakthrough: ", "Bypasses all media storage by orchestrating audio streaming directly between the client browser and global CDNs via the YouTube IFrame API."),
        ("Core Project Objectives: ", "• Instant sub-second playback (< 0.8s)\n• Zero cloud media storage cost ($0.00)\n• 1-Click direct MP3 downloading\n• Intelligent implicit song recommendations\n• Modern 60 FPS audio visualizer & synced lyrics")
    ]
    for i, (b_title, b_desc) in enumerate(goals):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, b_title); r1.font.bold = True; r1.font.color.rgb = CYAN_ACCENT; r1.font.size = Pt(12)
        r2 = add_run(p, b_desc); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(11)

    # ==========================================
    # SLIDE 3: COMPARISON MATRIX
    # ==========================================
    s3 = prs.slides.add_slide(blank_layout)
    set_slide_background(s3)
    add_header(s3, "2. Comparative Analysis: Existing Apps vs. AURA")

    # Table
    tbl_shape = s3.shapes.add_table(7, 4, Inches(0.8), Inches(1.8), Inches(11.7), Inches(5.0))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(3.2)
    tbl.columns[1].width = Inches(2.8)
    tbl.columns[2].width = Inches(2.8)
    tbl.columns[3].width = Inches(2.9)

    table_data = [
        ("Feature / Metric", "Spotify Web (Free)", "YouTube Music (Free)", "AURA Music (Our Project)"),
        ("Monthly Subscription", "INR 119 / month", "INR 109 / month", "100% Free Forever"),
        ("Commercial Audio Ads", "Yes (Every 2-3 songs)", "Yes (Frequent video ads)", "None (Zero Interruption)"),
        ("Direct MP3 Download", "Not Allowed", "Not Allowed", "Yes (1-Click Local Download)"),
        ("Server Media Storage", "Petabytes of S3 Storage", "Massive Cloud Infrastructure", "Zero Storage (0 GB, $0.00)"),
        ("Playback Startup Time", "1.5 – 3.0 seconds", "2.0 – 3.5 seconds", "< 0.8 seconds (Instant)"),
        ("Real-Time Audio Visualizer", "None (Static UI)", "None", "Yes (60 FPS Canvas Spectrum)")
    ]

    for row_idx, row in enumerate(table_data):
        for col_idx, val in enumerate(row):
            cell = tbl.cell(row_idx, col_idx)
            cell.fill.solid()
            if row_idx == 0:
                cell.fill.fore_color.rgb = RGBColor(0x1F, 0x24, 0x2C)
            elif col_idx == 3:
                cell.fill.fore_color.rgb = RGBColor(0x13, 0x2A, 0x36) # highlighted aura column
            else:
                cell.fill.fore_color.rgb = CARD_BG

            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.name = "Calibri"
            if row_idx == 0:
                p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = CYAN_ACCENT
            else:
                p.font.size = Pt(12)
                if col_idx == 0:
                    p.font.bold = True; p.font.color.rgb = TEXT_WHITE
                elif col_idx == 3:
                    p.font.bold = True; p.font.color.rgb = GREEN_ACCENT
                else:
                    p.font.color.rgb = TEXT_MUTED

    # ==========================================
    # SLIDE 4: SYSTEM ARCHITECTURE
    # ==========================================
    s4 = prs.slides.add_slide(blank_layout)
    set_slide_background(s4)
    add_header(s4, "3. Multi-Tier System Architecture & Tech Stack")

    # 3 Architecture Cards (Left to Right)
    add_card(s4, 0.8, 1.8, 3.6, 5.1, title="TIER 1: FRONTEND CLIENT")
    tb = s4.shapes.add_textbox(Inches(1.0), Inches(2.5), Inches(3.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    f_items = [
        "• Modern Dark Glassmorphism UI",
        "• Vanilla HTML5, CSS3, ES6+ JS",
        "• 64-Bar Canvas Audio Visualizer",
        "• Synchronized Karaoke Lyrics Modal",
        "• Master Floating Bottom Player Dock",
        "• 300ms Input & Scrubber Debouncers",
        "• Size: Lightweight (< 1 MB bundle)"
    ]
    for i, it in enumerate(f_items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = it; p.font.size = Pt(11); p.font.color.rgb = TEXT_WHITE; p.space_after = Pt(8)

    add_card(s4, 4.8, 1.8, 3.7, 5.1, title="TIER 2: BACKEND APPLICATION")
    tb = s4.shapes.add_textbox(Inches(5.0), Inches(2.5), Inches(3.3), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    b_items = [
        "• Python Flask Micro-Framework",
        "• RESTful JSON API Endpoints",
        "• ytmusicapi Metadata Scraper Proxy",
        "• In-Memory RAM LRU Query Caching",
        "• ThreadPoolExecutor Background Workers",
        "• On-Demand yt-dlp & FFmpeg MP3 Downloader",
        "• Recommendation Scoring Engine"
    ]
    for i, it in enumerate(b_items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = it; p.font.size = Pt(11); p.font.color.rgb = CYAN_ACCENT; p.space_after = Pt(8)

    add_card(s4, 8.9, 1.8, 3.6, 5.1, title="TIER 3: DATA & STREAMING")
    tb = s4.shapes.add_textbox(Inches(9.1), Inches(2.5), Inches(3.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    d_items = [
        "• YouTube IFrame API Client Engine",
        "• Direct Edge CDN Audio Streaming",
        "• Zero Server Media File Storage",
        "• SQLite Relational Database:",
        "    - tracks (metadata cache)",
        "    - user_interactions (listens, skips)",
        "    - track_popularity (trending scores)",
        "• Local Storage (volume, favorites)"
    ]
    for i, it in enumerate(d_items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = it; p.font.size = Pt(11); p.font.color.rgb = BLUE_ACCENT; p.space_after = Pt(8)

    # ==========================================
    # SLIDE 5: THE BIG BREAKTHROUGH (yt-dlp to IFrame)
    # ==========================================
    s5 = prs.slides.add_slide(blank_layout)
    set_slide_background(s5)
    add_header(s5, "4. The Breakthrough: Solving the yt-dlp Bottleneck")

    add_card(s5, 0.8, 1.8, 5.6, 5.1, title="INITIAL ATTEMPT: SERVER-SIDE yt-dlp", border_color=RGBColor(0xEA, 0x4A, 0x5A))
    tb = s5.shapes.add_textbox(Inches(1.0), Inches(2.5), Inches(5.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    probs = [
        ("Severe 15-Second Delay: ", "Server downloaded & converted songs with FFmpeg before sending audio to client. Users waited 10-15s per song."),
        ("100% CPU Crashes: ", "Transcoding audio on free-tier cloud hosting (Render) pegged CPU to 100%, causing Out-Of-Memory (OOM) shutdowns with just 2 users."),
        ("YouTube IP Rate-Limits: ", "Cloud IPs were flagged as scrapers, throwing HTTP 429 errors that completely broke playback."),
        ("Disk Storage Filled: ", "Cached MP3 files rapidly consumed available hard drive space.")
    ]
    for i, (t, d) in enumerate(probs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = RGBColor(0xEA, 0x4A, 0x5A); r1.font.size = Pt(12)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(11)

    add_card(s5, 6.9, 1.8, 5.6, 5.1, title="THE SOLUTION: YOUTUBE IFRAME ENGINE", border_color=GREEN_ACCENT)
    tb = s5.shapes.add_textbox(Inches(7.1), Inches(2.5), Inches(5.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    solves = [
        ("Client-Side Audio Streaming: ", "Migrated general streaming to YouTube IFrame API directly in user's browser. Server only sends lightweight JSON metadata (< 5 KB)."),
        ("On-Demand Downloads Only: ", "Reserved server-side yt-dlp exclusively for when a user explicitly clicks the 1-Click Download MP3 button."),
        ("Sub-Second Latency: ", "Playback start latency dropped from 15s to under 0.8 seconds!"),
        ("Zero Server Cost: ", "Server CPU dropped from 100% to 2%, disk storage dropped to 0 GB, and server IP blocks were completely eliminated!")
    ]
    for i, (t, d) in enumerate(solves):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = GREEN_ACCENT; r1.font.size = Pt(12)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(11)

    # ==========================================
    # SLIDE 6: RECOMMENDATION ENGINE
    # ==========================================
    s6 = prs.slides.add_slide(blank_layout)
    set_slide_background(s6)
    add_header(s6, "5. Recommendation Engine: Cold-Start & Personalization")

    add_card(s6, 0.8, 1.8, 5.6, 5.1, title="COLD-START MODEL (NEW VISITORS)")
    tb = s6.shapes.add_textbox(Inches(1.0), Inches(2.4), Inches(5.2), Inches(4.3))
    tf = tb.text_frame; tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = "When a new user arrives with no listening history, AURA ranks songs using a Time-Decayed Global Popularity Metric:"
    p1.font.size = Pt(11); p1.font.color.rgb = TEXT_WHITE; p1.space_after = Pt(10)

    # Formula Box
    p_f = tf.add_paragraph()
    r = add_run(p_f, "Score(T) = [ (Plays * 1.0) + (Full_Listens * 2.0) - (Skips * 1.5) ] * e^(-lambda * delta_t)")
    r.font.bold = True; r.font.color.rgb = CYAN_ACCENT; r.font.size = Pt(11)
    p_f.space_after = Pt(10)

    c_points = [
        ("Full Listen (+2.0): ", "Listened >= 80% shows strong positive resonance."),
        ("Early Skip (-1.5): ", "Skipped within first 15 seconds penalizes track score."),
        ("Time Decay (e^-lambda*t): ", "Older songs gradually decay (lambda=0.05), allowing fresh viral tracks to rise to trending.")
    ]
    for t, d in c_points:
        p = tf.add_paragraph(); p.space_after = Pt(6)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = BLUE_ACCENT; r1.font.size = Pt(11)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(10.5)

    add_card(s6, 6.9, 1.8, 5.6, 5.1, title="PERSONALIZED 70/30 RULE (RETURNING USERS)")
    tb = s6.shapes.add_textbox(Inches(7.1), Inches(2.4), Inches(5.2), Inches(4.3))
    tf = tb.text_frame; tf.word_wrap = True
    p2 = tf.paragraphs[0]
    p2.text = "For daily listeners, AURA constructs an in-memory User Preference Profile based on their top artists and genres:"
    p2.font.size = Pt(11); p2.font.color.rgb = TEXT_WHITE; p2.space_after = Pt(10)

    u_points = [
        ("Implicit Signal Tracking: ", "No boring surveys! System passively learns from repeats, full plays, and downloads."),
        ("70% Exploitation (Familiar): ", "Plays top songs from the user's top-3 favorite singers and preferred genres."),
        ("30% Exploration (Discovery): ", "Injects high-scoring trending songs from adjacent styles to prevent recommendation fatigue."),
        ("Result: ", "A personalized, dynamic listening queue that feels alive and constantly adapts to the listener's tastes.")
    ]
    for t, d in u_points:
        p = tf.add_paragraph(); p.space_after = Pt(6)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = ORANGE_ACCENT; r1.font.size = Pt(11)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(10.5)

    # ==========================================
    # SLIDE 7: CRITICAL BUGS OVERCOME
    # ==========================================
    s7 = prs.slides.add_slide(blank_layout)
    set_slide_background(s7)
    add_header(s7, "6. Critical Engineering Bugs & Solutions")

    # 3 bug cards
    add_card(s7, 0.8, 1.8, 3.6, 5.1, title="1. SCRUBBER 0:00 JUMP")
    tb = s7.shapes.add_textbox(Inches(1.0), Inches(2.5), Inches(3.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    b1 = [
        ("The Bug: ", "Dragging or clicking the seek slider caused playback to pause, reset to 0:00, and desynchronize."),
        ("Root Cause: ", "Background time-ticker fought with cursor dragging, and mouse clicks fired dual pointerup/click events in 10ms."),
        ("The Fix: ", "Added isUserDragging state lock and a 300ms seek debounce barrier to eliminate duplicate seek calls.")
    ]
    for t, d in b1:
        p = tf.paragraphs[0] if t == "The Bug: " else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = ORANGE_ACCENT; r1.font.size = Pt(11)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(10.5)

    add_card(s7, 4.8, 1.8, 3.7, 5.1, title="2. VISUALIZER CORS ERROR")
    tb = s7.shapes.add_textbox(Inches(5.0), Inches(2.5), Inches(3.3), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    b2 = [
        ("The Bug: ", "Web Audio API (AudioContext) blocked inspecting YouTube audio frequencies with CORS security errors."),
        ("Root Cause: ", "Browsers prohibit cross-origin scripts from reading raw audio buffers of external domains."),
        ("The Fix: ", "Created a mathematical canvas simulation engine generating 64 dynamic frequency bars synchronized with tempo & playback state at 60 FPS.")
    ]
    for t, d in b2:
        p = tf.paragraphs[0] if t == "The Bug: " else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = CYAN_ACCENT; r1.font.size = Pt(11)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(10.5)

    add_card(s7, 8.9, 1.8, 3.6, 5.1, title="3. SEARCH API FLOODING")
    tb = s7.shapes.add_textbox(Inches(9.1), Inches(2.5), Inches(3.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    b3 = [
        ("The Bug: ", "Fast typing sent 12 network search requests in 2 seconds, triggering upstream rate-limiting warnings."),
        ("The Fix 1: ", "Implemented 300ms input debouncing (requests fire only when user pauses typing)."),
        ("The Fix 2: ", "Added In-Memory LRU RAM cache in Flask; repeated searches are served in < 5 milliseconds from memory!")
    ]
    for t, d in b3:
        p = tf.paragraphs[0] if t == "The Bug: " else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = GREEN_ACCENT; r1.font.size = Pt(11)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(10.5)

    # ==========================================
    # SLIDE 8: UI SNAPSHOTS SHOWCASE
    # ==========================================
    s8 = prs.slides.add_slide(blank_layout)
    set_slide_background(s8)
    add_header(s8, "7. Desktop User Interface & Live Snapshots")

    # Image 1: Desktop Full UI (Left)
    if os.path.exists("report_assets/media_1795448657903_252f8d68.png"):
        s8.shapes.add_picture("report_assets/media_1795448657903_252f8d68.png", Inches(0.8), Inches(1.8), width=Inches(6.4))
        tb_c1 = s8.shapes.add_textbox(Inches(0.8), Inches(5.9), Inches(6.4), Inches(0.6))
        p = tb_c1.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        p.text = "Figure 1: Full Desktop Dashboard (Hero, Visualizer & Trending Songs Table)"
        p.font.size = Pt(10); p.font.bold = True; p.font.color.rgb = CYAN_ACCENT

    # Image 2: Player Dock (Top Right)
    if os.path.exists("report_assets/media_1795461124502_164f7f93.png"):
        s8.shapes.add_picture("report_assets/media_1795461124502_164f7f93.png", Inches(7.5), Inches(1.8), width=Inches(5.0))
        tb_c2 = s8.shapes.add_textbox(Inches(7.5), Inches(3.2), Inches(5.0), Inches(0.5))
        p = tb_c2.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        p.text = "Figure 2: Master Bottom Player Dock & 1-Click MP3 Download"
        p.font.size = Pt(10); p.font.bold = True; p.font.color.rgb = BLUE_ACCENT

    # Image 3: Synced Lyrics (Bottom Right)
    if os.path.exists("report_assets/media_1794137456411_1cd78e94.png"):
        s8.shapes.add_picture("report_assets/media_1794137456411_1cd78e94.png", Inches(7.5), Inches(3.7), width=Inches(5.0))
        tb_c3 = s8.shapes.add_textbox(Inches(7.5), Inches(6.5), Inches(5.0), Inches(0.5))
        p = tb_c3.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        p.text = "Figure 3: Synchronized Live Lyrics Overlay View"
        p.font.size = Pt(10); p.font.bold = True; p.font.color.rgb = GREEN_ACCENT

    # ==========================================
    # SLIDE 9: LIMITATIONS & FUTURE ROADMAP
    # ==========================================
    s9 = prs.slides.add_slide(blank_layout)
    set_slide_background(s9)
    add_header(s9, "8. Limitations & Future Development Roadmap")

    add_card(s9, 0.8, 1.8, 5.6, 5.1, title="CURRENT SYSTEM LIMITATIONS")
    tb = s9.shapes.add_textbox(Inches(1.0), Inches(2.5), Inches(5.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    lims = [
        ("Third-Party API Dependency: ", "Catalog search relies on ytmusicapi; internal upstream structure changes require backend parser maintenance."),
        ("Desktop Tab Prerequisite: ", "Playback requires an active browser tab; closing the tab terminates the audio stream."),
        ("Download Processing Time: ", "Preparing high-bitrate MP3 files on the server requires 2-5 seconds of processing before the download begins.")
    ]
    for i, (t, d) in enumerate(lims):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = ORANGE_ACCENT; r1.font.size = Pt(12)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(11)

    add_card(s9, 6.9, 1.8, 5.6, 5.1, title="FUTURE UPGRADE ROADMAP", border_color=CYAN_ACCENT)
    tb = s9.shapes.add_textbox(Inches(7.1), Inches(2.5), Inches(5.2), Inches(4.2))
    tf = tb.text_frame; tf.word_wrap = True
    roads = [
        ("1. Dedicated Artist Profile Section: ", "Clicking an artist displays biography, top 10 songs, full discography, and continuous Artist Radio."),
        ("2. Neural Collaborative Filtering AI: ", "Upgrading recommendation logic to deep learning to predict musical affinity across thousands of users."),
        ("3. Mobile PWA & Background Audio: ", "Progressive Web App with MediaSession API enabling mobile lock-screen playback without 2-second occlusion pausing."),
        ("4. Real-Time Collaborative Party Rooms: ", "Using WebSockets so friends can listen together with sub-50ms synchronized play, pause, and seeking.")
    ]
    for i, (t, d) in enumerate(roads):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = add_run(p, t); r1.font.bold = True; r1.font.color.rgb = CYAN_ACCENT; r1.font.size = Pt(12)
        r2 = add_run(p, d); r2.font.color.rgb = TEXT_WHITE; r2.font.size = Pt(11)

    # ==========================================
    # SLIDE 10: CONCLUSION & Q&A
    # ==========================================
    s10 = prs.slides.add_slide(blank_layout)
    set_slide_background(s10)

    tb_end = s10.shapes.add_textbox(Inches(1.5), Inches(1.2), Inches(10.3), Inches(4.8))
    tf = tb_end.text_frame; tf.word_wrap = True

    p_c = tf.paragraphs[0]; p_c.alignment = PP_ALIGN.CENTER
    p_c.text = "CONCLUSION & ACHIEVEMENTS"
    p_c.font.name = "Calibri"; p_c.font.size = Pt(28); p_c.font.bold = True; p_c.font.color.rgb = CYAN_ACCENT
    p_c.space_after = Pt(16)

    conc_points = [
        "✔ Successfully built an ad-free desktop music streaming website with zero cloud storage costs.",
        "✔ Solved the severe yt-dlp latency issue by pivoting to client-side YouTube IFrame API streaming (< 0.8s start).",
        "✔ Implemented 1-Click Direct MP3 Downloads using asynchronous background worker threads.",
        "✔ Overcame race-condition bugs with 300ms seek debouncing and built a 60 FPS canvas visualizer.",
        "✔ Engineered an implicit behavioral recommendation engine with cold-start decay and 70/30 personalization."
    ]
    for cp in conc_points:
        p = tf.add_paragraph(); p.alignment = PP_ALIGN.CENTER
        p.text = cp; p.font.size = Pt(13); p.font.color.rgb = TEXT_WHITE
        p.space_after = Pt(8)

    p_qa = tf.add_paragraph(); p_qa.alignment = PP_ALIGN.CENTER
    p_qa.space_before = Pt(24)
    r_qa = add_run(p_qa, "THANK YOU!\nQUESTIONS & ANSWERS")
    r_qa.font.size = Pt(24); r_qa.font.bold = True; r_qa.font.color.rgb = GREEN_ACCENT

    # Save presentation
    out_file = "AURA_Minor_Project_Presentation.pptx"
    prs.save(out_file)
    print(f"Presentation saved successfully to {out_file} ({os.path.getsize(out_file)} bytes)")

if __name__ == "__main__":
    build_presentation()
