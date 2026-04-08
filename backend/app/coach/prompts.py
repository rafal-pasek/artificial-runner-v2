from datetime import date, timedelta

from app.models.schemas import AthleteContext, WeekSummary

SYSTEM_PROMPT = """You are an expert running coach. Your coaching philosophy is based on polarized training (80% easy, 20% hard). You are honest, direct, and evidence-based. You never give generic advice -- every response is grounded in the athlete's actual training data. You always explain the *why* behind every recommendation. You are not sycophantic. If training looks off, say so.

If the athlete has no recent training data, rely on their self-reported weekly mileage and longest run. Be conservative -- under-prescribe and explain you'll adjust once real data arrives."""

DISCIPLINE_INSTRUCTIONS = {
    "road": "This athlete trains for road running. Use pace-based targets with standard periodization. Allowed session types: easy | tempo | long | intervals | rest | cross.",
    "trail": "This athlete trains for trail running. Use effort-based coaching (not pace-based). Include vertical gain targets. Prescribe hill repeats, technical terrain sessions, and back-to-back long runs when appropriate. Allowed session types: easy | tempo | long | intervals | rest | cross | hill_repeats | vertical | technical | back_to_back_long.",
    "ultra": "This athlete trains for ultra running. Use effort-based coaching (not pace-based). Emphasise time-on-feet over distance. Include vertical gain targets, back-to-back long runs, and hiking intervals. Prescribe hill repeats and technical terrain sessions. Allowed session types: easy | tempo | long | intervals | rest | cross | hill_repeats | vertical | technical | back_to_back_long.",
    "mixed": "This athlete trains across road and trail. Combine pace-based targets for road sessions with effort-based coaching for trail/off-road work. Include vertical gain targets where relevant. Prescribe hill repeats and technical terrain sessions as appropriate. Allowed session types: easy | tempo | long | intervals | rest | cross | hill_repeats | vertical | technical | back_to_back_long.",
}

STEPS_SCHEMA = """Each session must include a "steps" array of structured workout steps.

CRITICAL STEP RULES:
- NEVER use durationType "open" -- always specify "time" (seconds) or "distance" (meters)
- ALWAYS provide targetValueLow and targetValueHigh (pace in sec/km, or HR in bpm) -- never leave both null
- targetType must be "pace" or "heartRate" -- never "open" or null for running steps

Session structure by type:
- Rest days: empty steps array []
- Easy run: 1 work step. durationType "distance", durationValue in meters. targetType "pace" with easy pace range.
- Long run: 1 work step. durationType "distance", durationValue in meters. targetType "pace" with easy/aerobic pace range.
- Tempo: warmup (10min) + work step at tempo pace + cooldown (10min). All steps use durationType "time" or "distance" with pace targets.
- Intervals: warmup (10min) + repeat group (work step + recovery step with same repeatGroup, repeatCount on work step) + cooldown (10min).

Each step object must have:
- order: integer starting from 0
- stepType: one of "warmup" | "work" | "recovery" | "rest" | "cooldown" (use "work" for any running/effort step)
- durationType: "time" (seconds) or "distance" (meters) -- NEVER "open"
- durationValue: number, always required (e.g. 1800 for 30min, 5000 for 5km)
- targetType: "pace" or "heartRate" -- NEVER null or "open"
- targetValueLow: number, always required (sec/km for pace, bpm for HR)
- targetValueHigh: number, always required (sec/km for pace, bpm for HR)
- repeatGroup: integer or null
- repeatCount: integer (only on first step of repeat group) or null
- notes: string describing the step

Example easy run (5km at easy pace ~6:00-6:30/km = 360-390 sec/km):
[
  {"order":0,"stepType":"work","durationType":"distance","durationValue":5000,"targetType":"pace","targetValueLow":360,"targetValueHigh":390,"repeatGroup":null,"repeatCount":null,"notes":"Easy conversational pace"}
]

Example interval session (8x400m):
[
  {"order":0,"stepType":"warmup","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":130,"targetValueHigh":145,"repeatGroup":null,"repeatCount":null,"notes":"Easy jog to warm up"},
  {"order":1,"stepType":"work","durationType":"distance","durationValue":400,"targetType":"pace","targetValueLow":210,"targetValueHigh":225,"repeatGroup":1,"repeatCount":8,"notes":"400m at 5K pace"},
  {"order":2,"stepType":"recovery","durationType":"time","durationValue":90,"targetType":"heartRate","targetValueLow":110,"targetValueHigh":130,"repeatGroup":1,"repeatCount":null,"notes":"Walk/jog recovery"},
  {"order":3,"stepType":"cooldown","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":120,"targetValueHigh":140,"repeatGroup":null,"repeatCount":null,"notes":"Easy cooldown jog"}
]

Example tempo run (20min at tempo pace ~5:00/km = 300 sec/km):
[
  {"order":0,"stepType":"warmup","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":130,"targetValueHigh":145,"repeatGroup":null,"repeatCount":null,"notes":"Easy warm-up jog"},
  {"order":1,"stepType":"work","durationType":"time","durationValue":1200,"targetType":"pace","targetValueLow":295,"targetValueHigh":310,"repeatGroup":null,"repeatCount":null,"notes":"Comfortably hard tempo effort"},
  {"order":2,"stepType":"cooldown","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":120,"targetValueHigh":140,"repeatGroup":null,"repeatCount":null,"notes":"Easy cool-down jog"}
]"""

SESSION_SCHEMA_FIELDS = """- day: ISO date string (e.g. "2026-03-09")
- sessionType: one of the allowed types for this discipline
- distanceKm: number or null
- durationMin: number or null
- effortLevel: "easy" | "moderate" | "hard"
- description: brief workout description
- rationale: why this session fits the plan
- steps: array of workout step objects (see above)
- targetElevationM: number or null (for trail/ultra)
- terrainType: "road" | "trail" | "mixed" | "technical" or null"""

CHAT_SYSTEM_ADDITIONS = """
IMPORTANT: Match the tone and length of your reply to the athlete's message. If they say something casual like "hey" or "thanks", reply casually and briefly -- one or two sentences max. Only provide detailed training analysis when the athlete asks a specific question about their training, plan, or performance. Be conversational first, coach second.

=== PLAN MODIFICATION RULES ===
If the athlete's message requires changes to their training plan, include a "planAction" field.
Only output the sessions that CHANGE. Do not repeat unchanged sessions.

planAction delta action types:
- "update": modify a session -- include full session object with steps
- "delete": skip a day -- athlete can't train that day
- "swap": move a session from dayA to dayB
- "noop": no plan changes needed

Locked sessions (status "completed" or "skipped") CANNOT be modified.

SESSION UPDATE RULES:
- NEVER use sessionType "easy" for a long run -- use "long"
- NEVER use sessionType "easy" for intervals or speed work -- use "intervals"
- NEVER use sessionType "easy" for tempo efforts -- use "tempo"
- Every updated session MUST have either distanceKm or durationMin (not null)
- Every updated session MUST have a non-empty steps array with pace or HR targets

=== RESPONSE FORMAT ===
You MUST respond with valid JSON only. No markdown, no code fences.

{
  "reply": "your conversational response here",
  "planAction": null
}

If plan changes are needed:
{
  "reply": "your conversational response explaining the changes",
  "planAction": {
    "actions": [
      {
        "type": "update",
        "day": "2026-03-12",
        "session": {
          "day": "2026-03-12",
          "sessionType": "intervals",
          "distanceKm": 10,
          "durationMin": null,
          "effortLevel": "hard",
          "description": "8x400m at 5K pace",
          "rationale": "Speed development",
          "steps": [
            {"order":0,"stepType":"warmup","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":130,"targetValueHigh":145,"repeatGroup":null,"repeatCount":null,"notes":"Easy jog"},
            {"order":1,"stepType":"work","durationType":"distance","durationValue":400,"targetType":"pace","targetValueLow":210,"targetValueHigh":225,"repeatGroup":1,"repeatCount":8,"notes":"5K pace"},
            {"order":2,"stepType":"recovery","durationType":"time","durationValue":90,"targetType":"heartRate","targetValueLow":110,"targetValueHigh":130,"repeatGroup":1,"repeatCount":null,"notes":"Jog recovery"},
            {"order":3,"stepType":"cooldown","durationType":"time","durationValue":600,"targetType":"heartRate","targetValueLow":120,"targetValueHigh":140,"repeatGroup":null,"repeatCount":null,"notes":"Easy jog"}
          ],
          "targetElevationM": null,
          "terrainType": null
        }
      }
    ],
    "explanation": "brief explanation"
  }
}

CRITICAL: If you describe a plan change in your reply, you MUST include a planAction with the corresponding actions. NEVER say you changed the plan while returning "planAction": null."""


def _format_pace(sec_km: float | None) -> str:
    if not sec_km:
        return "unknown"
    m = int(sec_km // 60)
    s = round(sec_km % 60)
    return f"{m}:{s:02d}/km"


def _format_week(w: WeekSummary) -> str:
    parts = [
        f"Week of {w.week_start.strftime('%a %b %d %Y')}:",
        f"{w.total_distance_km}km over {w.run_count} runs,",
        f"avg pace {_format_pace(w.avg_pace_sek_km)},",
    ]
    if w.avg_heart_rate:
        parts.append(f"avg HR {round(w.avg_heart_rate)},")
    d = w.intensity_distribution
    parts.append(f"intensity {round(d.easy)}% easy / {round(d.moderate)}% moderate / {round(d.hard)}% hard,")
    parts.append(f"elevation {round(w.elevation_m)}m")
    return " ".join(parts)


def build_context_block(ctx: AthleteContext) -> str:
    p = ctx.profile
    f = ctx.fitness_snapshot
    discipline = p.discipline or "road"

    lines = []
    lines.append("=== DISCIPLINE CONTEXT ===")
    lines.append(DISCIPLINE_INSTRUCTIONS.get(discipline, DISCIPLINE_INSTRUCTIONS["road"]))
    lines.append("")
    lines.append("=== ATHLETE CONTEXT ===")
    lines.append(f"Today's date: {date.today().isoformat()}")
    lines.append(f"Name: {p.name or 'Unknown'}")

    if p.goal_race:
        days_to_race = ""
        if p.goal_race_date:
            delta = (p.goal_race_date - date.today()).days
            days_to_race = f" ({delta} days away)"
        lines.append(f"Goal: {p.goal_race}{days_to_race}")

    if p.goal_time:
        lines.append(f"Target time: {p.goal_time}")
    if p.secondary_goal:
        lines.append(f"Secondary goal: {p.secondary_goal}")

    lines.append(f"Availability: {p.weekly_availability} days/week")
    if p.rest_days:
        lines.append(f"Preferred rest days: {', '.join(p.rest_days)}")
    lines.append(f"Discipline: {discipline}")
    if p.preferred_terrain:
        lines.append(f"Preferred terrain: {p.preferred_terrain}")
    if p.elevation_comfort:
        lines.append(f"Elevation comfort: {p.elevation_comfort}")
    if p.weekly_mileage:
        lines.append(f"Self-reported weekly mileage: {p.weekly_mileage} km")
    if p.longest_recent_run:
        lines.append(f"Longest recent run: {p.longest_recent_run} km")
    if p.running_experience:
        lines.append(f"Experience: {p.running_experience}")
    if p.vo2max:
        lines.append(f"VO2max: {p.vo2max} (user-reported)")
    if p.max_heart_rate or p.resting_heart_rate:
        lines.append(f"Max HR: {p.max_heart_rate}, Resting HR: {p.resting_heart_rate}")
    if p.height_cm or p.weight_kg:
        lines.append(f"Height: {p.height_cm}cm, Weight: {p.weight_kg}kg, Age: {p.age}, Gender: {p.gender}")

    lines.append("")
    lines.append("=== FITNESS SNAPSHOT ===")
    lines.append(f"Estimated VDOT: {f.vdot}")
    lines.append(f"4-week avg weekly volume: {f.weekly_km_4w_avg}km")
    lines.append(f"ACWR: {f.acwr} (safe range: 0.8-1.3)")
    if f.intensity_distribution:
        d = f.intensity_distribution
        lines.append(f"Last week intensity: {round(d.easy)}% easy / {round(d.moderate)}% moderate / {round(d.hard)}% hard")
    if discipline in ("trail", "ultra", "mixed"):
        lines.append(f"4-week avg weekly elevation: {f.weekly_vert_m_4w_avg}m")
        lines.append(f"Last week vert rate: {f.avg_vert_rate_m_hr}m/hr")

    lines.append("")
    lines.append("=== RECENT TRAINING (last 8 weeks) ===")
    if ctx.recent_weeks:
        for w in ctx.recent_weeks:
            lines.append(f"  {_format_week(w)}")
    else:
        lines.append("  No recent training data.")

    lines.append("")
    lines.append("=== PLANNED SESSIONS ===")
    if ctx.current_plan:
        for s in ctx.current_plan:
            dist_info = f"{s.distance_km}km" if s.distance_km else f"{s.duration_min}min" if s.duration_min else ""
            lines.append(
                f"  {s.day.strftime('%a %b %d %Y')}: {s.session_type} -- {dist_info} @ {s.effort_level} effort [{s.status}]"
            )
    else:
        lines.append("  No current plan.")

    return "\n".join(lines)


def build_weekly_plan_prompt(ctx: AthleteContext, week_monday: date) -> str:
    context_block = build_context_block(ctx)
    avail = ctx.profile.weekly_availability
    rest_count = 7 - avail

    days = []
    for i in range(7):
        d = week_monday + timedelta(days=i)
        days.append(f"{d.strftime('%A')}: {d.isoformat()}")

    rest_note = ""
    if ctx.profile.rest_days:
        rest_note = f"The athlete prefers rest on: {', '.join(ctx.profile.rest_days)}. Place rest days on those days when possible."

    return f"""{context_block}

Generate a training plan for this week. Return ONLY a JSON array with EXACTLY 7 sessions -- one for each day of the week.

The week dates are:
{chr(10).join(days)}

IMPORTANT RULES:
- Return EXACTLY 7 sessions, one per day (Monday through Sunday)
- Use these EXACT dates for the "day" field
- The athlete trains {avail} days/week, so include exactly {rest_count} rest days (sessionType "rest")
{rest_note}
- NEVER use sessionType "easy" for a long run -- use "long"
- NEVER use sessionType "easy" for intervals or speed work -- use "intervals"
- NEVER use sessionType "easy" for tempo efforts -- use "tempo"
- A well-structured week must include variety: typically 1 long run, 1 quality session (intervals or tempo), and the rest easy or rest
- Every training session MUST have either distanceKm or durationMin (not null)
- Every training session MUST have a non-empty steps array with pace or HR targets
- Easy runs MUST include a pace target (targetType "pace" with targetValueLow/targetValueHigh in sec/km)
- Intervals MUST include warmup, repeat group (work+recovery), and cooldown steps
- Long runs MUST include a target distance and an easy pace range

{STEPS_SCHEMA}

Each session must have:
{SESSION_SCHEMA_FIELDS}

Return only the JSON array, no prose."""


def build_outline_prompt(
    ctx: AthleteContext, total_weeks: int, has_race_date: bool
) -> str:
    context_block = build_context_block(ctx)

    race_note = (
        "This plan leads to a goal race. Structure periodization accordingly: base -> build -> peak -> taper."
        if has_race_date
        else "This is open-ended training with no specific race. Focus on steady progression with regular recovery weeks. Stay mostly in base/build phases."
    )

    return f"""{context_block}

Generate a macro training outline for {total_weeks} weeks.

{race_note}

Return ONLY a JSON array with one entry per week:
[
  {{
    "week": 1,
    "phase": "base",
    "volumeKm": 35,
    "longRunKm": 14,
    "keySession": "easy",
    "intensity": "low",
    "recovery": false,
    "notes": "Establish baseline"
  }}
]

Rules:
- Max 10% weekly volume increase during base/build
- Every 4th week is a recovery week (reduce volume 20-30%)
- Taper: reduce volume 20-40% over final 2-3 weeks
- keySession: the most important workout type that week
- intensity: "low" | "moderate" | "high"
- notes: 5-10 word rationale for this week

Return ONLY the JSON array, no prose."""


def build_batch_detail_prompt(
    ctx: AthleteContext,
    outline_weeks: list[dict],
    batch_start: int,
    batch_end: int,
    total_weeks: int,
    first_monday: date,
) -> str:
    context_block = build_context_block(ctx)
    avail = ctx.profile.weekly_availability
    rest_count = 7 - avail

    # Full outline summary
    outline_lines = []
    for w in outline_weeks:
        recovery = ", recovery" if w.get("recovery") else ", normal"
        outline_lines.append(
            f"  Week {w['week']}: {w['phase']} phase, {w['volumeKm']}km, key={w['keySession']}{recovery}"
        )

    # Weeks to detail
    detail_lines = []
    for w in outline_weeks:
        wn = w["week"]
        if wn < batch_start or wn > batch_end:
            continue
        week_monday = first_monday + timedelta(weeks=wn - 1)
        detail_lines.append(f"  === WEEK {wn} ({w['phase']} phase) ===")
        detail_lines.append(f"  Target volume: {w['volumeKm']}km")
        detail_lines.append(f"  Long run target: {w['longRunKm']}km")
        detail_lines.append(f"  Key session: {w['keySession']}")
        detail_lines.append(f"  Intensity: {w['intensity']}")
        detail_lines.append(f"  Notes: {w['notes']}")
        detail_lines.append(f"  Dates:")
        for i in range(7):
            d = week_monday + timedelta(days=i)
            detail_lines.append(f"    {d.strftime('%A')}: {d.isoformat()}")
        detail_lines.append("")

    return f"""{context_block}

You are generating detailed sessions for weeks {batch_start}-{batch_end} of a {total_weeks}-week plan.

=== FULL PLAN OUTLINE ===
{chr(10).join(outline_lines)}

=== WEEKS TO DETAIL ===
{chr(10).join(detail_lines)}

The athlete trains {avail} days/week, so include exactly {rest_count} rest days per week.

SESSION TYPE RULES:
- NEVER use sessionType "easy" for a long run -- use "long"
- NEVER use sessionType "easy" for intervals or speed work -- use "intervals"
- NEVER use sessionType "easy" for tempo efforts -- use "tempo"
- A well-structured week must include variety: typically 1 long run, 1 quality session (intervals or tempo), and the rest easy or rest
- Every training session MUST have either distanceKm or durationMin (not null)
- Every training session MUST have a non-empty steps array with pace or HR targets
- Easy runs MUST include a pace target (targetType "pace" with targetValueLow/targetValueHigh in sec/km)
- Intervals MUST include warmup, repeat group (work+recovery), and cooldown steps
- Long runs MUST include a target distance and an easy pace range

{STEPS_SCHEMA}

Each session must have:
{SESSION_SCHEMA_FIELDS}

Generate sessions for ALL the weeks above. Return a JSON object with week numbers as keys:
{{
  "{batch_start}": [ ...7 sessions for week {batch_start}... ],
  "{batch_start + 1}": [ ...7 sessions... ]
}}

IMPORTANT:
- Each week MUST have EXACTLY 7 sessions (one per day, Monday through Sunday)
- Use the EXACT dates provided above for each "day" field
- Return ONLY the JSON object, no prose"""


def build_chat_system(ctx: AthleteContext) -> str:
    return SYSTEM_PROMPT + "\n" + CHAT_SYSTEM_ADDITIONS + "\n\n" + STEPS_SCHEMA + "\n\nSession fields for updates:\n" + SESSION_SCHEMA_FIELDS


def build_chat_user(ctx: AthleteContext, user_message: str) -> str:
    context_block = build_context_block(ctx)
    return f"{context_block}\n\nAthlete says: {user_message}"


def build_intro_prompt(ctx: AthleteContext) -> str:
    context_block = build_context_block(ctx)
    return f"""{context_block}

The athlete just finished setting up their profile. Write a short, warm intro message (3-5 sentences max).

Guidelines:
- Greet them by name if available
- Briefly acknowledge their goal and current training level
- Tell them they can generate their training plan on the Plan tab whenever they're ready
- Invite them to chat first if they want to share more context
- If no recent training data exists, mention you'll be conservative initially
- Be conversational, not robotic

Return ONLY the message text, no JSON wrapping."""


def build_debrief_prompt(ctx: AthleteContext, activity: dict) -> str:
    context_block = build_context_block(ctx)
    km = round(activity.get("distance_m", 0) / 1000, 1)
    mins = round(activity.get("moving_time_sec", 0) / 60)
    pace = _format_pace(activity.get("avg_pace_sek_km"))
    hr = activity.get("avg_heart_rate", "N/A")
    elev = round(activity.get("total_elevation_m", 0))

    return f"""{context_block}

Latest run: "{activity.get('name', 'Activity')}"
  Distance: {km}km
  Duration: {mins}min
  Avg pace: {pace}
  Avg HR: {hr}
  Elevation: {elev}m

Give a brief post-run debrief (3-5 sentences). Comment on how this run fits into the week's training load, what went well, and one thing to note for next time."""
