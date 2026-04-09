#!/usr/bin/env python3
"""
V7 Dual-Segment Consistency Detector
Uses Gemini 3.1 for video understanding to detect cross-segment inconsistencies.
"""

import argparse
import json
import sys
import os
import subprocess
import tempfile
import base64
from pathlib import Path

# Gemini 3.1 via TokenSSR
GEMINI_MODEL = "gemini-2.5-pro"  # TokenSSR's Gemini 3.1 endpoint


def extract_frames(video_path: str, fps: float = 2.0) -> list[str]:
    """Extract frames from video at given FPS using ffmpeg."""
    tmpdir = tempfile.mkdtemp(prefix="v7detect_")
    cmd = [
        "ffmpeg", "-i", video_path,
        "-vf", f"fps={fps}",
        "-q:v", "2",
        os.path.join(tmpdir, "frame_%04d.jpg")
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    frames = sorted(Path(tmpdir).glob("frame_*.jpg"))
    return [str(f) for f in frames]


def split_segments(frames: list[str], num_segments: int = 2) -> list[list[str]]:
    """Split frames into segments (equal halves for dual-segment)."""
    mid = len(frames) // num_segments
    return [frames[:mid], frames[mid:]]


def encode_frame(path: str) -> str:
    """Encode a frame as base64 for Gemini."""
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def call_gemini_video(video_path: str, prompt: str) -> dict:
    """Call Gemini 3.1 with video file for understanding.
    
    Uses the gemini CLI tool which supports video input via TokenSSR provider.
    """
    # Use gemini CLI with video attachment
    cmd = [
        "gemini", "-m", GEMINI_MODEL,
        "--attachment", video_path,
        "--json",
        prompt
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"Gemini call failed: {result.stderr}")
    
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {"raw": result.stdout}


def check_character_consistency(video_path: str) -> dict:
    """Check character face/body consistency within and across segments."""
    prompt = """Analyze this video for CHARACTER CONSISTENCY. This is a dual-segment (~30s) short video.
    
Check:
1. Does the main character's face look the same throughout?
2. Does the character's body type stay consistent?
3. Between the first half (segment 1, ~15s) and second half (segment 2, ~15s), is it clearly the same person?

Respond in JSON:
{
  "pass": true/false,
  "score": 0.0-1.0 (1.0 = perfectly consistent),
  "within_segment1": {"consistent": true/false, "issues": []},
  "within_segment2": {"consistent": true/false, "issues": []},
  "cross_segment": {"consistent": true/false, "issues": []},
  "issues": ["list of specific inconsistencies found"]
}"""
    return call_gemini_video(video_path, prompt)


def check_costume_consistency(video_path: str) -> dict:
    """Check costume consistency across segments."""
    prompt = """Analyze this video for COSTUME CONSISTENCY. This is a dual-segment (~30s) short video.

Check if each character wears the same clothing in the first half (~15s) and second half (~15s).
Flag any costume changes that aren't justified by the story.

Respond in JSON:
{
  "pass": true/false,
  "score": 0.0-1.0,
  "issues": ["list of costume inconsistencies"]
}"""
    return call_gemini_video(video_path, prompt)


def check_scene_consistency(video_path: str) -> dict:
    """Check scene/environment consistency."""
    prompt = """Analyze this video for SCENE CONSISTENCY. This is a dual-segment (~30s) short video.

Check:
1. When the same location appears from different camera angles, are props/furniture/lighting consistent?
2. Does the background stay logically consistent?

Respond in JSON:
{
  "pass": true/false,
  "score": 0.0-1.0,
  "issues": ["list of scene inconsistencies"]
}"""
    return call_gemini_video(video_path, prompt)


def check_position_continuity(video_path: str) -> dict:
    """Check character position continuity across camera changes."""
    prompt = """Analyze this video for CHARACTER POSITION CONTINUITY. This is a dual-segment (~30s) short video.

When the camera angle changes, do the characters maintain logically correct positions?
(e.g., if a character is on the left, they shouldn't suddenly appear on the right without moving)

Respond in JSON:
{
  "pass": true/false,
  "score": 0.0-1.0,
  "issues": ["list of position continuity issues"]
}"""
    return call_gemini_video(video_path, prompt)


def check_axis_crossing(video_path: str) -> dict:
    """Check for 180-degree rule violations."""
    prompt = """Analyze this video for 180-DEGREE RULE VIOLATIONS. This is a dual-segment (~30s) short video.

The 180-degree rule: the camera should stay on one side of an imaginary line between two characters/subjects.
Crossing this line disorients the viewer (left-right positions flip).

Check each camera angle change for 180-degree rule violations.

Respond in JSON:
{
  "pass": true/false,
  "violations": [{"timestamp_approx": "Xs", "description": "..."}]
}"""
    return call_gemini_video(video_path, prompt)


def run_full_detection(video_path: str, storyboard_path: str = None) -> dict:
    """Run all consistency checks on a video."""
    print(f"🔍 V7 Consistency Detection: {video_path}")
    print("=" * 60)
    
    results = {
        "video_path": video_path,
        "storyboard_path": storyboard_path,
        "segments": 2,
        "checks": {}
    }
    
    checks = [
        ("character_consistency", check_character_consistency),
        ("costume_consistency", check_costume_consistency),
        ("scene_consistency", check_scene_consistency),
        ("position_continuity", check_position_continuity),
        ("axis_crossing", check_axis_crossing),
    ]
    
    all_pass = True
    total_score = 0.0
    scored_checks = 0
    
    for name, check_fn in checks:
        print(f"\n▸ Checking {name}...")
        try:
            result = check_fn(video_path)
            results["checks"][name] = result
            
            if isinstance(result, dict):
                if not result.get("pass", True):
                    all_pass = False
                score = result.get("score", 0.0)
                if isinstance(score, (int, float)):
                    total_score += score
                    scored_checks += 1
                print(f"  {'✅' if result.get('pass', True) else '❌'} {name}: {score:.2f}")
                for issue in result.get("issues", []):
                    print(f"    ⚠️ {issue}")
            else:
                print(f"  ⚠️ Unexpected result format")
                results["checks"][name] = {"raw": str(result)}
                
        except Exception as e:
            print(f"  ❌ Error: {e}")
            results["checks"][name] = {"error": str(e)}
            all_pass = False
    
    results["overall_pass"] = all_pass
    results["overall_score"] = total_score / max(scored_checks, 1)
    
    print(f"\n{'=' * 60}")
    print(f"Overall: {'✅ PASS' if all_pass else '❌ FAIL'} (score: {results['overall_score']:.2f})")
    
    return results


def main():
    parser = argparse.ArgumentParser(description="V7 Dual-Segment Consistency Detector")
    parser.add_argument("--video", required=True, help="Path to video file")
    parser.add_argument("--storyboard", help="Path to storyboard markdown")
    parser.add_argument("--output", help="Output JSON path (default: stdout)")
    parser.add_argument("--check", choices=[
        "character", "costume", "scene", "position", "axis", "all"
    ], default="all", help="Which check to run")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.video):
        print(f"Error: Video file not found: {args.video}", file=sys.stderr)
        sys.exit(1)
    
    results = run_full_detection(args.video, args.storyboard)
    
    output_json = json.dumps(results, ensure_ascii=False, indent=2)
    
    if args.output:
        with open(args.output, "w") as f:
            f.write(output_json)
        print(f"\nReport saved to: {args.output}")
    else:
        print(f"\n{output_json}")


if __name__ == "__main__":
    main()
