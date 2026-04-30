import os
import re
import random
from flask import Flask, render_template_string, request, url_for

app = Flask(__name__)
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "scripts")
SPINTAX_RE = re.compile(r"\{\{RANDOM\|(.*?)\}\}", re.DOTALL)


def natural_key(s):
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r"(\d+)", s)]


def resolve_spintax(text, seed=None):
    rng = random.Random(seed)
    def pick(m):
        opts = [v.strip() for v in m.group(1).split("|")]
        return rng.choice(opts)
    return SPINTAX_RE.sub(pick, text)


def scan_campaigns():
    """Returns {campaign: {step: [variant, ...]}}"""
    result = {}
    if not os.path.isdir(SCRIPTS_DIR):
        return result
    for campaign in sorted(os.listdir(SCRIPTS_DIR), key=natural_key):
        cpath = os.path.join(SCRIPTS_DIR, campaign)
        if not os.path.isdir(cpath):
            continue
        steps = {}
        for step in sorted(os.listdir(cpath), key=natural_key):
            spath = os.path.join(cpath, step)
            if not os.path.isdir(spath):
                continue
            variants = sorted(
                [f[:-3] for f in os.listdir(spath) if f.endswith(".md")],
                key=natural_key,
            )
            if variants:
                steps[step] = variants
        if steps:
            result[campaign] = steps
    return result


def read_raw(campaign, step, variant):
    path = os.path.join(SCRIPTS_DIR, campaign, step, f"{variant}.md")
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse_email(raw):
    lines = raw.strip().split("\n")
    subject, body_start = "", 0
    if lines and lines[0].lower().startswith("subject:"):
        subject = lines[0][len("subject:"):].strip()
        body_start = 2 if len(lines) > 1 and not lines[1].strip() else 1
    body = "\n".join(lines[body_start:]).strip()
    return subject, body


TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Spintax Previewer</title>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: #0d0f1a;
  color: #e2e8f0;
  display: flex;
  height: 100vh;
  overflow: hidden;
}

/* ── Sidebar ── */
.sidebar {
  width: 230px;
  min-width: 230px;
  background: #111320;
  border-right: 1px solid #1c1f35;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
}

.sidebar-header {
  padding: 18px 14px 10px;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: .13em;
  text-transform: uppercase;
  color: #3d4460;
  border-bottom: 1px solid #1c1f35;
  flex-shrink: 0;
}

.campaign-btn {
  display: block;
  padding: 12px 14px;
  font-size: 12.5px;
  color: #6b7280;
  text-decoration: none;
  border-left: 3px solid transparent;
  line-height: 1.45;
  transition: background .13s, color .13s;
}
.campaign-btn:hover { background: #161929; color: #cbd5e1; }
.campaign-btn.active {
  background: #161d3a;
  color: #818cf8;
  border-left-color: #818cf8;
}

/* ── Main ── */
.main {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-width: 0;
}

/* Topbar */
.topbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 24px;
  background: #111320;
  border-bottom: 1px solid #1c1f35;
  flex-shrink: 0;
}

.topbar-title {
  font-size: 14px;
  font-weight: 600;
  color: #f1f5f9;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.var-badge {
  font-size: 11px;
  color: #3d4460;
  font-family: monospace;
  white-space: nowrap;
}

.btn-new {
  padding: 7px 15px;
  background: #818cf8;
  color: #0d0f1a;
  border: none;
  border-radius: 7px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  text-decoration: none;
  white-space: nowrap;
  transition: opacity .15s;
}
.btn-new:hover { opacity: .82; }

/* Step bar */
.step-bar {
  display: flex;
  gap: 4px;
  padding: 9px 24px;
  background: #0d0f1a;
  border-bottom: 1px solid #1c1f35;
  overflow-x: auto;
  flex-shrink: 0;
}

.step-tab {
  padding: 5px 13px;
  font-size: 12px;
  font-weight: 600;
  border-radius: 6px;
  text-decoration: none;
  color: #4b5563;
  border: 1px solid transparent;
  white-space: nowrap;
  transition: all .13s;
}
.step-tab:hover { color: #94a3b8; background: #161929; }
.step-tab.active {
  color: #818cf8;
  background: #161d3a;
  border-color: #2a3170;
}

/* Variant bar */
.variant-bar {
  display: flex;
  gap: 6px;
  padding: 9px 24px;
  background: #0d0f1a;
  border-bottom: 1px solid #1c1f35;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.variant-tab {
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  border-radius: 7px;
  text-decoration: none;
  color: #4b5563;
  border: 1px solid #1c1f35;
  transition: all .13s;
}
.variant-tab:hover { color: #e2e8f0; background: #161929; border-color: #2d3148; }
.variant-tab.active {
  color: #0d0f1a;
  background: #818cf8;
  border-color: #818cf8;
}

/* Scroll / email */
.scroll-area {
  flex: 1;
  overflow-y: auto;
  padding: 24px;
}

.email-card {
  max-width: 640px;
  background: #111320;
  border: 1px solid #1c1f35;
  border-radius: 10px;
  overflow: hidden;
}

.email-subject {
  padding: 13px 20px;
  background: #0d0f1a;
  border-bottom: 1px solid #1c1f35;
  font-size: 13px;
  color: #6b7280;
}
.email-subject strong { color: #f1f5f9; margin-right: 6px; }

.email-body {
  padding: 22px 20px;
  font-size: 14px;
  line-height: 1.8;
  color: #cbd5e1;
  white-space: pre-wrap;
}

/* Empty state */
.empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: #3d4460;
  gap: 10px;
  font-size: 14px;
  text-align: center;
  padding: 40px;
}
.empty-icon { font-size: 40px; }
.empty-hint { font-size: 12px; color: #2a2f4a; }
</style>
</head>
<body>

<aside class="sidebar">
  <div class="sidebar-header">Campaigns</div>
  {% for c in campaigns %}
    {% set first_step = campaigns[c].keys() | list | first %}
    {% set first_variant = campaigns[c][first_step][0] %}
    <a class="campaign-btn {% if c == active_campaign %}active{% endif %}"
       href="{{ url_for('index', campaign=c, step=first_step, variant=first_variant, seed=seed) }}">
      {{ c }}
    </a>
  {% endfor %}
</aside>

<div class="main">

{% if active_campaign and active_step and active_variant %}

  <div class="topbar">
    <span class="topbar-title">{{ active_campaign }}</span>
    <span class="var-badge">variation #{{ seed }}</span>
    <a class="btn-new"
       href="{{ url_for('index', campaign=active_campaign, step=active_step, variant=active_variant, seed=next_seed) }}">
      ↻ New Variation
    </a>
  </div>

  <div class="step-bar">
    {% for step in campaigns[active_campaign] %}
      {% set step_variants = campaigns[active_campaign][step] %}
      {% set pick_variant = active_variant if active_variant in step_variants else step_variants[0] %}
      <a class="step-tab {% if step == active_step %}active{% endif %}"
         href="{{ url_for('index', campaign=active_campaign, step=step, variant=pick_variant, seed=seed) }}">
        {{ step }}
      </a>
    {% endfor %}
  </div>

  <div class="variant-bar">
    {% for v in campaigns[active_campaign][active_step] %}
      <a class="variant-tab {% if v == active_variant %}active{% endif %}"
         href="{{ url_for('index', campaign=active_campaign, step=active_step, variant=v, seed=seed) }}">
        {{ v }}
      </a>
    {% endfor %}
  </div>

  <div class="scroll-area">
    <div class="email-card">
      <div class="email-subject">
        <strong>Subject:</strong>{{ subject }}
      </div>
      <div class="email-body">{{ body }}</div>
    </div>
  </div>

{% else %}
  <div class="empty">
    <span class="empty-icon">📁</span>
    <span>No campaigns found.</span>
    <span class="empty-hint">Create a subfolder inside scripts/ to get started.</span>
  </div>
{% endif %}

</div>
</body>
</html>"""


@app.route("/")
def index():
    campaigns = scan_campaigns()
    all_campaigns = list(campaigns.keys())

    active_campaign = request.args.get("campaign")
    if not active_campaign or active_campaign not in campaigns:
        active_campaign = all_campaigns[0] if all_campaigns else None

    active_step = active_variant = None
    subject = body = ""

    if active_campaign:
        steps = campaigns[active_campaign]
        all_steps = list(steps.keys())

        active_step = request.args.get("step")
        if not active_step or active_step not in steps:
            active_step = all_steps[0] if all_steps else None

        if active_step:
            variants = steps[active_step]
            active_variant = request.args.get("variant")
            if not active_variant or active_variant not in variants:
                active_variant = variants[0] if variants else None

    try:
        seed = int(request.args.get("seed", random.randint(1, 99999)))
    except (ValueError, TypeError):
        seed = random.randint(1, 99999)

    next_seed = seed
    while next_seed == seed:
        next_seed = random.randint(1, 99999)

    if active_campaign and active_step and active_variant:
        raw = read_raw(active_campaign, active_step, active_variant)
        resolved = resolve_spintax(raw, seed=seed)
        subject, body = parse_email(resolved)

    return render_template_string(
        TEMPLATE,
        campaigns=campaigns,
        active_campaign=active_campaign,
        active_step=active_step,
        active_variant=active_variant,
        seed=seed,
        next_seed=next_seed,
        subject=subject,
        body=body,
    )


if __name__ == "__main__":
    print("\n  Spintax Previewer → http://localhost:5050\n")
    app.run(debug=True, port=5050)
