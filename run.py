"""Start Razer Lite. Double-click this file, or run:  python run.py"""
import sys

if __name__ == "__main__":
    if "--restore" in sys.argv:
        from razer_lite.restore import restore
        sys.exit(restore())
    from razer_lite.app import main
    main()
