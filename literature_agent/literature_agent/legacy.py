import argparse
import sys
from .core import OllamaClient, load_corpus, verify, write_report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify a claim against a local JSONL literature corpus.")
    parser.add_argument("--claim", required=True)
    parser.add_argument("--corpus", required=True)
    parser.add_argument("--conditions", default="")
    parser.add_argument("--top-k", type=int, default=3)
    parser.add_argument("--max-context-chars", type=int, default=30000)
    parser.add_argument("--dry-run", action="store_true", help="Retrieve and prepare prompt; never produce a scientific verdict")
    parser.add_argument("--model", help="Name of an already installed local Ollama model")
    parser.add_argument("--ollama-url", default="http://localhost:11434")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--output", default="runs/report", help="Output path prefix (.json and .md will be appended)")
    args = parser.parse_args(argv)
    if not args.dry_run and not args.model:
        parser.error("Use --model for real inference, or --dry-run for retrieval only")
    if args.timeout <= 0 or args.top_k < 1 or args.max_context_chars < 1:
        parser.error("timeout, top-k and max-context-chars must be positive")
    try:
        corpus = load_corpus(args.corpus)
        client = None if args.dry_run else OllamaClient(args.model, args.ollama_url, args.timeout)
        report = verify(args.claim, corpus, conditions=args.conditions, top_k=args.top_k,
                        client=client, max_chars=args.max_context_chars)
        paths = write_report(report, args.output)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"status={report['status']} verdict={report['verdict']} demo_only={report['demo_only']}")
    for path in paths:
        print(path.resolve())
    return 2 if report["status"] == "invalid_model_output" else 0


if __name__ == "__main__":
    sys.exit(main())
