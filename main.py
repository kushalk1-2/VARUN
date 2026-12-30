"""Start VARUN with: python main.py"""
from brain import Coordinator
from monitor import format_system_stats

AGENTS = {"1": "Codex", "2": "Antigravity", "3": "Claude"}


def choose_agent(question):
    print("1) Codex  2) Antigravity  3) Claude")
    return AGENTS.get(input(question).strip(), "")


def main():
    coordinator = Coordinator()
    print("VARUN is ready. Agents are placeholders for now.")
    try:
        while True:
            print("\n1) Individual  2) Team  3) Review  4) System status  0) Exit")
            choice = input("Mode: ").strip()
            if choice == "0":
                break
            if choice not in ("1", "2", "3", "4"):
                print("Please type 0, 1, 2, 3 or 4.")
                continue
            try:
                if choice == "1":
                    agent = choose_agent("Agent: ")
                    results = coordinator.individual(agent, input("Task: "))
                elif choice == "2":
                    results = coordinator.team(input("Task: "))
                elif choice == "3":
                    author = choose_agent("Who wrote the work? ")
                    results = coordinator.review(author, input("Task: "))
                else:
                    coordinator.logger.info("system_status")
                    results = [format_system_stats()]
                print(*results, sep="\n")
            except ValueError as error:
                print(error)
    except (KeyboardInterrupt, EOFError):
        print()
    print("VARUN stopped.")


if __name__ == "__main__":
    main()
