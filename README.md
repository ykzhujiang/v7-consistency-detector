# V7 Dual-Segment Consistency Detector

自动检测双 Segment 短剧视频的跨段一致性问题。

## 检测维度（全部为刚性约束）

| 维度 | 说明 |
|------|------|
| 人物一致性 | 面孔/体型在 Segment 内 + 跨 Segment 是否一致 |
| 服装一致性 | 同一角色跨 Segment 服装不变 |
| 场景一致性 | 不同机位下同一场景的布局/道具/光线 |
| 位置连续性 | 不同机位下人物位置是否合理 |
| 越轴检测 | 是否违反 180 度规则 |

## 使用方法

```bash
python detect.py --video path/to/video.mp4 --storyboard path/to/storyboard.md --output report.json
```

## 技术栈
- Python 3 + ffmpeg
- Gemini 3.1 (via TokenSSR provider) 视频理解
- 结构化 JSON 检测报告

## 输出示例
```json
{
  "video_path": "video.mp4",
  "segments": 2,
  "checks": {
    "character_consistency": {"pass": true, "score": 0.95, "issues": []},
    "costume_consistency": {"pass": true, "score": 1.0, "issues": []},
    "scene_consistency": {"pass": false, "score": 0.6, "issues": ["桌上道具在切换机位后消失"]},
    "position_continuity": {"pass": true, "score": 0.9, "issues": []},
    "axis_crossing": {"pass": true, "violations": []}
  },
  "overall_pass": false,
  "overall_score": 0.89
}
```

## 检测报告

每次检测在 `reports/` 目录下生成详细报告，包含：
- 实验 ID 关联
- 5 维度独立评分 (0-10)
- 每维度 good/bad 详细反馈
- 截帧/证据
- 改进建议

详见 `reports/TEMPLATE.md`。
