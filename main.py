import os
import sys
import json
import glob

# Ensure UTF-8 output encoding for Windows console
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from src.coordinator import Coordinator

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    output_dir = os.path.join(base_dir, "output")
    
    os.makedirs(output_dir, exist_ok=True)
    
    # Locate input files
    input_dir = os.path.join(base_dir, "input", "input")
    if not os.path.exists(input_dir) or not glob.glob(os.path.join(input_dir, "EC_*.json")):
        input_dir = os.path.join(base_dir, "input")

    input_files = sorted(glob.glob(os.path.join(input_dir, "EC_*.json")))
    print(f"Found {len(input_files)} input cases in {input_dir}")

    coordinator = Coordinator(data_dir=data_dir)

    for file_path in input_files:
        filename = os.path.basename(file_path)
        with open(file_path, "r", encoding="utf-8") as f:
            case_input = json.load(f)

        result = coordinator.process_case(case_input)

        out_path = os.path.join(output_dir, filename)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    # Write trace.jsonl
    trace_path = os.path.join(base_dir, "trace.jsonl")
    with open(trace_path, "w", encoding="utf-8") as f:
        for trace in coordinator.get_traces():
            f.write(json.dumps(trace, ensure_ascii=False) + "\n")

    print(f"Successfully processed {len(input_files)} cases.")
    print(f"Output files saved to: {output_dir}")
    print(f"Trace log saved to: {trace_path}")

if __name__ == "__main__":
    main()
