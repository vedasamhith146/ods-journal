"""Seed the demo vault with realistic journal data."""
import shutil
from datetime import date, timedelta
from pathlib import Path
import config
import db
import vault_fs


def seed_demo():
    """Populate the demo vault with 14 days of journal entries, mind facts, sparks, and profile."""
    
    # Clear existing demo vault
    demo_path = config.get_vault_path("demo")
    shutil.rmtree(demo_path, ignore_errors=True)
    
    # Initialize database
    db.init_db("demo")
    
    # Generate 14 days of journal entries
    today = date.today()
    start_date = today - timedelta(days=13)
    
    # Realistic journal entries with varied moods
    entries_data = [
        {
            "mood": "focused",
            "energy": "high",
            "tags": ["work", "ai", "breakthrough"],
            "headline": "Finally cracked the retrieval pipeline",
            "body": "Spent the morning debugging the vector search integration. The cosine similarity scores were inverted somehow—classic off-by-one in the normalization step. Once I fixed it, the relevance jumped from 0.3 to 0.87. Small win, but it feels huge after three days of staring at embeddings. The local AI app is starting to feel real now. Need to tackle the streaming responses next, but for today I'll celebrate this fix."
        },
        {
            "mood": "drained",
            "energy": "low",
            "tags": ["procrastination", "guilt"],
            "headline": "Another day of scrolling instead of building",
            "body": "Woke up at 6am ready to work on the GPU optimization, then somehow ended up watching YouTube videos about Rust for 90 minutes. The procrastination loop is real. I opened the codebase, saw the messy async code, felt overwhelmed, and closed the laptop. Now it's 9pm and I'm behind again. The GPU is still a dream. Tomorrow I need to just start—open the file, write one function, ignore the rest."
        },
        {
            "mood": "grateful",
            "energy": "medium",
            "tags": ["morning", "walk", "clarity"],
            "headline": "Morning walk cleared my head",
            "body": "Took a 30-minute walk before checking email. The crisp air and quiet streets helped me think through the memory architecture problem I've been stuck on. Realized I'm overcomplicating the context window management—just need a simple sliding window with importance scoring. Sometimes stepping away is the best debugging tool. Came back and implemented it in 20 minutes. Grateful for this app that forces me to pause and reflect."
        },
        {
            "mood": "thoughtful",
            "energy": "medium",
            "tags": ["gpu", "budget", "planning"],
            "headline": "GPU savings update",
            "body": "Checked my savings account—$1,240 toward the RTX 4070. Still $760 to go. At my current rate of $200/month, that's almost four more months. The temptation to buy now on credit is strong, but I'm holding firm. Building this local AI app has taught me patience and financial discipline. Every dollar saved is a dollar that won't become debt. The GPU will be worth waiting for."
        },
        {
            "mood": "focused",
            "energy": "high",
            "tags": ["coding", "late-night", "flow"],
            "headline": "Midnight coding session paid off",
            "body": "Started refactoring the prompt templates at 11pm, lost track of time, and it's now 2am. But the code is finally clean. Extracted the system prompts into a separate module, added proper error handling, and the whole thing is more maintainable. The late-night focus is real—no notifications, no meetings, just me and the problem. Worth the sleep debt for this kind of progress."
        },
        {
            "mood": "calm",
            "energy": "medium",
            "tags": ["reflection", "progress"],
            "headline": "Looking back at two weeks of building",
            "body": "Opened the journal from two weeks ago and realized how far I've come. Back then I was struggling with basic setup; now I have a working retrieval system and a clear roadmap. The daily writing habit is helping me see patterns I'd miss otherwise—like how procrastination spikes after successful days, or how morning walks consistently solve afternoon problems. Small breakthroughs compound."
        },
        {
            "mood": "frustrated",
            "energy": "low",
            "tags": ["bugs", "debugging"],
            "headline": "Fighting with async/await",
            "body": "The streaming response feature refuses to work. I've been debugging for three hours and the async generator keeps hanging. Tried every Stack Overflow solution, added print statements everywhere, still nothing. The error messages are useless. I want to throw the laptop out the window. Maybe I should sleep on it? But the frustration is building. This is why I need the GPU—to run smaller models locally and avoid these API latency issues."
        },
        {
            "mood": "determined",
            "energy": "high",
            "tags": ["procrastination", "momentum"],
            "headline": "Broke through the procrastination wall",
            "body": "Set a timer for 25 minutes and committed to just opening the file and reading the code. No pressure to write anything. But once I started reading, I found the bug—it was a missing await on line 47. Fixed it in two minutes. The procrastination wasn't about the work itself; it was about the overwhelm of not knowing where to start. Breaking it into tiny steps changes everything."
        },
        {
            "mood": "grateful",
            "energy": "medium",
            "tags": ["community", "learning"],
            "headline": "Someone on Reddit helped",
            "body": "Posted my streaming issue on r/Python and got a response within an hour. Turns out I needed to use asyncio.create_task instead of just calling the coroutine. Simple fix, but I would have never figured it out alone. The developer community is amazing. This is why I love building in public—sharing struggles leads to shared solutions. Tomorrow I'll pay it forward by answering someone else's question."
        },
        {
            "mood": "thoughtful",
            "energy": "medium",
            "tags": ["future", "vision"],
            "headline": "What this app could become",
            "body": "Sitting here thinking about the long-term vision. Right now it's a journal with AI features, but what if it became a personal knowledge graph? Every entry, every spark, every commitment—connected and searchable. The local AI could learn my patterns, surface relevant memories at the right moment, help me see blind spots. That's the dream. But first, one feature at a time. Today I just need to finish the export functionality."
        },
        {
            "mood": "calm",
            "energy": "medium",
            "tags": ["morning", "routine"],
            "headline": "Morning routine is sticking",
            "body": "Three weeks of the 6am wake-up and morning walk routine, and it's finally automatic. No more fighting the alarm, no more guilt about hitting snooze. The walk has become meditation in motion—I'm processing problems without even trying. This journal app started as a productivity tool, but the real benefit is the habit it's helping me build. Consistency over intensity."
        },
        {
            "mood": "focused",
            "energy": "high",
            "tags": ["gpu", "research", "decision"],
            "headline": "Decided on the RTX 4070",
            "body": "Spent the evening comparing GPUs. The 4070 hits the sweet spot for my use case—enough VRAM for 13B models, efficient power draw, reasonable price. The 4080 is overkill, and the 3060 is too limited. I'll stick with the savings plan and buy it in March. Having a concrete target makes the waiting easier. The local AI app will be faster and more private once that hardware arrives."
        },
        {
            "mood": "drained",
            "energy": "low",
            "tags": ["late-night", "scrolling"],
            "headline": "Lost to the algorithm again",
            "body": "Opened Twitter 'just to check one thing' and somehow spent 45 minutes reading threads about productivity apps I'll never use. The late-night scrolling trap is real. My eyes are tired, my brain is foggy, and I have nothing to show for today except wasted time. Tomorrow I'm installing a screen time limiter. The journal app needs a feature that detects doom-scrolling and intervenes."
        },
        {
            "mood": "grateful",
            "energy": "medium",
            "tags": ["progress", "momentum"],
            "headline": "Two-week streak complete",
            "body": "Just realized I've journaled every day for two weeks straight. The streak matters—not because of the number, but because it proves I can show up consistently. The app's heatmap is filling in, the Memory Echo is surfacing old insights, and the Mirror questions are getting sharper. This small daily practice is building something bigger than any single feature. Grateful for the momentum."
        }
    ]
    
    # Save entries using both vault_fs and db
    for i, entry_data in enumerate(entries_data):
        entry_date = (start_date + timedelta(days=i)).isoformat()
        
        # Save to filesystem
        vault_fs.save_entry(
            date_str=entry_date,
            body=entry_data["body"],
            mood=entry_data["mood"],
            energy=entry_data["energy"],
            tags=entry_data["tags"],
            headline=entry_data["headline"],
            closed=True,
            vault_name="demo"
        )
        
        # Save to database
        db.upsert_entry({
            "date": entry_date,
            "mood": entry_data["mood"],
            "energy": entry_data["energy"],
            "tags": entry_data["tags"],
            "headline": entry_data["headline"],
            "body": entry_data["body"],
            "word_count": len(entry_data["body"].split()),
            "closed": 1
        }, vault_name="demo")
    
    # Add 5 approved Mind Model items
    mind_facts = [
        {"category": "goal", "content": "Build a local AI journal app with privacy-first design", "day_offset": 0},
        {"category": "principle", "content": "Consistency over intensity—small daily actions compound", "day_offset": 10},
        {"category": "habit", "content": "Morning walk before checking email", "day_offset": 2},
        {"category": "project", "content": "Complete the streaming response feature", "day_offset": 0},
        {"category": "blocker", "content": "Late-night scrolling destroys next-day focus", "day_offset": 12}
    ]
    
    for fact in mind_facts:
        fact_id = db.add_mind_fact(
            category=fact["category"],
            content=fact["content"],
            source_date=str(start_date + timedelta(days=fact["day_offset"])),
            vault_name="demo"
        )
        db.update_mind_fact(fact_id, status="approved", vault_name="demo")
    
    # Add 2 achieved goals
    achieved_goals = [
        {"category": "goal", "content": "Set up the basic journal app structure"},
        {"category": "goal", "content": "Implement vector search for memory retrieval"}
    ]
    
    for goal in achieved_goals:
        fact_id = db.add_mind_fact(
            category=goal["category"],
            content=goal["content"],
            source_date=(today - timedelta(days=7)).isoformat(),
            vault_name="demo"
        )
        db.update_mind_fact(fact_id, status="achieved", vault_name="demo")
    
    # Add 3 Quick Sparks
    sparks = [
        "The best debugging tool is a 20-minute walk away from the screen",
        "Procrastination is usually overwhelm in disguise—break it into tiny steps",
        "Local AI means privacy, speed, and no API bills"
    ]
    
    for spark in sparks:
        vault_fs.append_spark(spark, vault_name="demo")
    
    # Save profile
    vault_fs.save_profile({"name": "Alex"}, vault_name="demo")
    
    # Add 4 pre-seeded Demo Mirror conversations
    d0 = start_date.isoformat()
    d2 = (start_date + timedelta(days=2)).isoformat()
    d10 = (start_date + timedelta(days=10)).isoformat()
    d11 = (start_date + timedelta(days=11)).isoformat()
    d12 = (start_date + timedelta(days=12)).isoformat()
    d13 = (start_date + timedelta(days=13)).isoformat()
    
    db.save_mirror_chat(
        "What are my main goals and blockers right now?",
        f"Your main goal is building a local AI journal app with privacy-first design, backed by your hardware target to buy an RTX 4070 in March [{d11}].\n\nYour biggest blocker is late-night scrolling on Twitter, which leaves you feeling drained and undermines next-day focus [{d12}]. You've already committed to installing a screen time limiter while keeping your two-week journaling streak alive [{d13}].",
        [
            {"date": d11, "headline": "Hardware decision — RTX 4070", "excerpt": "Decided on the RTX 4070 for March to power local AI faster and privately."},
            {"date": d12, "headline": "Late-night scrolling trap", "excerpt": "Opened Twitter just to check one thing and lost 45 minutes; planning a screen time limiter."},
            {"date": d13, "headline": "Two-week journaling streak", "excerpt": "Just realized I've journaled every day for two weeks straight."}
        ],
        lens="",
        vault_name="demo"
    )
    
    db.save_mirror_chat(
        "Where am I going wrong lately?",
        f"You've built a consistent morning walk and wake-up routine [{d10}], but you're letting algorithmic feeds hijack your focus — opening Twitter 'just to check one thing' and losing 45 minutes to doom-scrolling [{d12}]. Installing the screen time limiter you planned is the most direct fix.",
        [
            {"date": d12, "headline": "Late-night scrolling trap", "excerpt": "Spent 45 minutes scrolling Twitter, leaving eyes tired and brain foggy."},
            {"date": d10, "headline": "Morning routine automatic", "excerpt": "Three weeks of the 6am wake-up and morning walk routine finally feels automatic."}
        ],
        lens="",
        vault_name="demo"
    )
    
    db.save_mirror_chat(
        f"Compare {d0} and {d12}",
        f"- **{d0}**: You felt focused and scored a major technical win fixing an inverted cosine similarity score in your retrieval pipeline (jumping relevance from 0.3 to 0.87) [{d0}].\n- **{d12}**: You felt drained after losing 45 minutes to doom-scrolling on Twitter and resolved to install a screen time limiter [{d12}].\n\nThe contrast is clear: deep building energizes you, while passive scrolling drains your focus.",
        [
            {"date": d0, "headline": "Retrieval breakthrough", "excerpt": "Fixed inverted cosine similarity score, boosting relevance from 0.3 to 0.87."},
            {"date": d12, "headline": "Late-night scrolling trap", "excerpt": "Lost 45 minutes to Twitter doom-scrolling; resolved to install a screen time limiter."}
        ],
        lens="",
        vault_name="demo"
    )
    
    db.save_mirror_chat(
        "Summarize my past week",
        f"Over the past week you broke through procrastination with a 25-minute timer, solidified your automatic 6am morning walk routine [{d10}], locked in your March RTX 4070 hardware plan [{d11}], caught yourself in a Twitter scrolling trap and planned a screen time limiter [{d12}], and celebrated a full two-week journaling streak [{d13}].",
        [
            {"date": d10, "headline": "Morning routine automatic", "excerpt": "Morning walk feels like meditation after three weeks."},
            {"date": d11, "headline": "Hardware decision — RTX 4070", "excerpt": "Balanced VRAM and power draw; set March as the target purchase date."},
            {"date": d12, "headline": "Late-night scrolling trap", "excerpt": "Recognized the scrolling pattern and planned a screen time limiter."},
            {"date": d13, "headline": "Two-week journaling streak", "excerpt": "Consistency matters more than the number itself."}
        ],
        lens="",
        vault_name="demo"
    )
    
    print("Demo vault seeded successfully!")
    print(f"  - 14 journal entries ({start_date} to {today})")
    print(f"  - 5 approved mind facts")
    print(f"  - 2 achieved goals")
    print(f"  - 3 quick sparks")
    print(f"  - 4 sample Mirror conversations")
    print(f"  - Profile: Alex")


if __name__ == "__main__":
    seed_demo()
