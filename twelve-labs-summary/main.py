from twelvelabs import TwelveLabs
from pathlib import Path

import os

client = TwelveLabs(api_key=os.environ["TL_API_KEY"])

video_map = {
    "elastic_disaster_recovery_service": "693351136ea66b268c3bc9ee",
    "zydus_implemented_regulated_dr": "6933521aa7016957067a9c72"
}

prompt = """
Analyze this video and create a comprehensive markdown document summarizing the disaster recovery (DR) strategies discussed. The document should be formatted for presentation in a meeting and include:

1. **Introduction**: Brief overview of what disaster recovery strategies are covered in the video

2. **DR Strategies Identified**: List each disaster recovery strategy mentioned, using any shorthand terms (like "DR") as they appear in the video

3. **Detailed Analysis**: For each DR strategy identified, provide:
   - Clear explanation of what the strategy entails
   - Key merits/benefits/advantages mentioned
   - Limitations/challenges/drawbacks discussed
   - Any specific use cases or scenarios where it's recommended
   - Cost considerations if mentioned

4. **Comparative Summary**: If multiple strategies are discussed, include a comparison table highlighting the key differences

5. **Key Takeaways**: Bullet points of the most important insights about DR strategies from the video

6. **Recommendations**: Any specific recommendations or best practices mentioned in the video

Format the output in clean, professional markdown suitable for sharing in a business meeting. Use headers, bullet points, and tables where appropriate for clarity.
"""

for video in video_map:
    try:
        result = client.summarize(
            video_id=video_map[video],
            type="summary",
            prompt=prompt,
            temperature=0.2
        )
        file = Path(__file__).parent.joinpath(f"{video}.md")
        with file.open("w", encoding="utf-8") as _file:
            if result.summary:
                _file.write(result.summary)
            else:
                print(f"Warning: No summary generated for {video}")
    except Exception as e:
        print(f"Error processing {video}: {e}")

