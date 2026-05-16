from models import init_db

def main():
    Session = init_db("sqlite:///mpkitsw.db")
    print("DB initialized: mpkitsw.db")

if __name__ == '__main__':
    main()
