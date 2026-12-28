import threading
from bot_user import main as user_main
from bot_agent import main as agent_main
from bot_owner import main as owner_main

if __name__ == "__main__":
    t1 = threading.Thread(target=user_main)
    t2 = threading.Thread(target=agent_main)
    t3 = threading.Thread(target=owner_main)
    t1.start()
    t2.start()
    t3.start()
    t1.join()
    t2.join()
    t3.join()
