import argparse

import uvicorn

from konkur.review.app import DEFAULT_HANDOFF, DEFAULT_WORKSPACE, create_app


def main():
    parser = argparse.ArgumentParser(description="Local Persian question Review Studio")
    parser.add_argument("--handoff", default=DEFAULT_HANDOFF)
    parser.add_argument("--workspace", default=DEFAULT_WORKSPACE)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    app = create_app(args.handoff, args.workspace)
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
