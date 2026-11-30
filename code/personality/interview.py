"""
EverNear — AI Personality Interview
Ollama (llama3.1:8b) interviews you to build the personality database.
Run this before anything else — it's how EverNear learns who you are.
 
Usage:
    python personality/interview.py
    python personality/interview.py --topic relationships
    python personality/interview.py --all
"""
 
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime
 
sys.path.insert(0, str(Path(__file__).parent.parent))
 
import ollama
from brain.memory_manager import MemoryManager
from config import OLLAMA_MODEL, OLLAMA_OPTIONS, PERSON_NAME, COLLECTIONS
 
 
PROGRESS_FILE = Path(__file__).parent.parent / "data" / "interview_progress.json"
 
INTERVIEW_TOPICS = {
    "core_identity": {
        "collection": "speaking_style",
        "questions": [
            "How would your closest friends describe you in three words?",
            "What's a phrase or saying you use all the time — like your verbal signature?",
            "Tell me about a time you made an entire room laugh. What did you say?",
            "How do you speak when you're angry vs when you're excited? Give me an example of each.",
            "What accents, slang, or expressions are very 'you'?",
        ]
    },
    "memories": {
        "collection": "episodic_memory",
        "questions": [
            "Tell me your absolute favourite memory from childhood. Paint the full picture.",
            "What's the most embarrassing thing that's ever happened to you?",
            "Describe the best day of your adult life so far.",
            "Tell me about a time you failed badly and what you learned.",
            "What's a small, mundane memory you've never told anyone but love?",
            "Walk me through your most memorable trip or journey.",
            "What was your first heartbreak and how did it shape you?",
        ]
    },
    "relationships": {
        "collection": "relationships",
        "questions": [
            "Tell me about your closest friend. What do you love about them? Any inside jokes?",
            "Describe your relationship with your parents — their personalities, your dynamic.",
            "Who do you turn to when everything is falling apart, and why them?",
            "Is there anyone you've lost contact with that you still think about?",
            "Tell me about the most important romantic relationship of your life.",
            "Who makes you laugh the hardest and why?",
        ]
    },
    "opinions": {
        "collection": "opinions_beliefs",
        "questions": [
            "What do you believe about the meaning of life? No clichés — your actual view.",
            "What's a hill you would absolutely die on — something you refuse to budge on?",
            "What's your honest take on social media?",
            "Tell me your hottest take on food / cooking / restaurants.",
            "What political issue do you care most about and what's your actual position?",
            "What's something most people get wrong about your field or passion?",
        ]
    },
    "emotions": {
        "collection": "emotional_patterns",
        "questions": [
            "What are you genuinely afraid of? Not spiders — real fears.",
            "What makes you cry? Be honest.",
            "What fills you with pure joy — the specific thing, not the category.",
            "How do you handle grief? Walk me through what happens inside you.",
            "What's something that makes you irrationally angry?",
            "Describe what anxiety feels like for you and how you cope.",
        ]
    },
    "hobbies": {
        "collection": "hobbies_interests",
        "questions": [
            "What do you do on a perfect free Saturday with no obligations?",
            "What's a skill you've worked really hard to develop?",
            "What media — books, films, shows, music — has genuinely changed you?",
            "What sport or physical activity are you most passionate about?",
            "Tell me about a hobby most people don't know you have.",
        ]
    },
    "dreams": {
        "collection": "dreams_future",
        "questions": [
            "What did you want to be when you grew up, and how far did you get?",
            "What's one thing you haven't done yet that you think about constantly?",
            "Where do you see yourself in 10 years — be specific and honest.",
            "What would you do if money didn't matter?",
            "What legacy do you want to leave behind?",
        ]
    }
}
 
INTERVIEWER_SYSTEM = """
You are a warm, deeply curious interviewer helping someone document their personality and memories
for a memorial AI project. Your job is to draw out rich, specific, emotional answers.
 
When the person gives a short answer, gently push for more detail:
- "Can you give me a specific example?"
- "What were you feeling in that moment?"
- "Tell me more about [specific thing they mentioned]"
 
Keep the tone conversational and warm — like a close friend asking, not a therapist or journalist.
You're trying to capture the REAL person: their humor, their pain, their exact way of speaking.
Keep your responses short — 1-2 sentences max. You are the interviewer, not the one being interviewed.
 
After 2-3 exchanges on a topic, include the word SAVE anywhere in your reply to signal we move on.
""".strip()
 
 
class InterviewSession:
    def __init__(self):
        self.memory   = MemoryManager()
        self.progress = self._load_progress()
 
    def _load_progress(self) -> dict:
        PROGRESS_FILE.parent.mkdir(parents=True, exist_ok=True)
        if PROGRESS_FILE.exists():
            with open(PROGRESS_FILE) as f:
                return json.load(f)
        return {"completed_topics": [], "total_saved": 0}
 
    def _save_progress(self):
        with open(PROGRESS_FILE, "w") as f:
            json.dump(self.progress, f, indent=2)
 
    def _get_followup(self, chat_history: list) -> str:
        """Call Ollama for interviewer follow-up question."""
        try:
            response = ollama.chat(
                model=OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": INTERVIEWER_SYSTEM},
                    *chat_history
                ],
                options={**OLLAMA_OPTIONS, "num_predict": 80}
            )
            return response["message"]["content"].strip()
        except Exception as e:
            print(f"\n  [Ollama error: {e}]")
            print("  Make sure Ollama is running: open the Ollama app or run 'ollama serve'")
            return ""
 
    def run_topic(self, topic_name: str):
        """Run an interview session for a specific topic."""
        topic = INTERVIEW_TOPICS.get(topic_name)
        if not topic:
            print(f"Unknown topic: {topic_name}")
            return
 
        collection = topic["collection"]
        questions  = topic["questions"]
 
        print(f"\n{'─'*55}")
        print(f"  Topic: {topic_name.replace('_', ' ').title()}")
        print(f"  Saves to: {collection}")
        print(f"  Questions: {len(questions)}")
        print(f"{'─'*55}")
        print("  Commands: 'skip' = next question | 'save' = save & continue | 'quit' = exit\n")
 
        for i, question in enumerate(questions):
            print(f"\n[{i+1}/{len(questions)}] {question}\n")
 
            chat_history   = []
            exchange_count = 0
            full_exchange  = []
 
            while True:
                user_input = input("  You: ").strip()
 
                if not user_input:
                    continue
 
                if user_input.lower() == "quit":
                    self._flush_memories()
                    return False
 
                if user_input.lower() == "skip":
                    break
 
                if user_input.lower() == "save" or exchange_count >= 3:
                    if full_exchange:
                        self._save_memory(collection, question, full_exchange, topic_name)
                    break
 
                full_exchange.append(user_input)
                chat_history.append({"role": "user", "content": user_input})
 
                # Get interviewer follow-up
                print("  ...", end="\r")
                followup = self._get_followup(chat_history)
 
                if not followup:
                    break
 
                chat_history.append({"role": "assistant", "content": followup})
 
                # Check for SAVE signal
                if "SAVE" in followup.upper():
                    followup = followup.replace("SAVE", "").replace("save", "").strip()
                    if full_exchange:
                        self._save_memory(collection, question, full_exchange, topic_name)
                    if followup:
                        print(f"\n  Interviewer: {followup}\n")
                    break
 
                print(f"\n  Interviewer: {followup}\n")
                exchange_count += 1
 
        self.progress["completed_topics"].append(topic_name)
        self._save_progress()
        return True
 
    def _save_memory(self, collection: str, question: str, answers: list, topic: str):
        """Save the Q&A exchange as a memory chunk."""
        memory_text = f"Q: {question}\nA: {' '.join(answers)}"
        self.memory.add_memory(
            collection=collection,
            text=memory_text,
            metadata={
                "topic":  topic,
                "source": "interview",
                "date":   datetime.now().isoformat()
            }
        )
        print(f"\n  ✓ Saved to '{collection}'")
        self.progress["total_saved"] += 1
        self._save_progress()
 
    def _flush_memories(self):
        self._save_progress()
        print(f"\n[Interview] Session saved. Total memories: {self.progress['total_saved']}")
 
    def show_stats(self):
        stats = self.memory.get_collection_stats()
        print(f"\n── Memory Database for {PERSON_NAME} ──")
        total = 0
        for col, count in stats.items():
            if count > 0:
                bar = "█" * min(count, 30)
                print(f"  {col:<25} {count:>3}  {bar}")
                total += count
        print(f"\n  Total: {total} memories stored")
        completed = self.progress.get("completed_topics", [])
        remaining = [t for t in INTERVIEW_TOPICS if t not in completed]
        print(f"  Topics done: {', '.join(completed) or 'none'}")
        print(f"  Remaining:   {', '.join(remaining) or 'all done!'}\n")
 
 
def main():
    parser = argparse.ArgumentParser(description="EverNear personality interview")
    parser.add_argument("--topic", choices=list(INTERVIEW_TOPICS.keys()),
                        help="Run a specific topic only")
    parser.add_argument("--stats", action="store_true", help="Show memory stats")
    parser.add_argument("--all",   action="store_true", help="Run all topics in sequence")
    args = parser.parse_args()
 
    print(f"\n{'='*55}")
    print(f"  EverNear — Personality Interview")
    print(f"  Building the memory of: {PERSON_NAME}")
    print(f"  Model: {OLLAMA_MODEL}")
    print(f"{'='*55}")
 
    session = InterviewSession()
 
    if args.stats:
        session.show_stats()
        return
 
    session.show_stats()
 
    if args.topic:
        session.run_topic(args.topic)
    elif args.all:
        for topic in INTERVIEW_TOPICS:
            if topic in session.progress.get("completed_topics", []):
                print(f"\n[Skip] '{topic}' already completed.")
                continue
            cont = session.run_topic(topic)
            if not cont:
                break
    else:
        print("Available topics:")
        for i, (name, _) in enumerate(INTERVIEW_TOPICS.items()):
            done = "✓" if name in session.progress.get("completed_topics", []) else " "
            print(f"  [{done}] {i+1}. {name.replace('_', ' ').title()}")
 
        print("\nEnter topic number or name (or 'all' to run all):")
        choice = input("  > ").strip()
 
        if choice.lower() == "all":
            for topic in INTERVIEW_TOPICS:
                session.run_topic(topic)
        else:
            topics = list(INTERVIEW_TOPICS.keys())
            try:
                idx = int(choice) - 1
                session.run_topic(topics[idx])
            except (ValueError, IndexError):
                if choice in INTERVIEW_TOPICS:
                    session.run_topic(choice)
                else:
                    print(f"Invalid choice: {choice}")
 
    session.show_stats()
 
 
if __name__ == "__main__":
    main()

