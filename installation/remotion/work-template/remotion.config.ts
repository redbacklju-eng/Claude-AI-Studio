import {Config} from '@remotion/cli/config';
import {existsSync} from 'fs';

// Render with the Mac's installed Chrome when there is one; otherwise Remotion uses its own headless browser
// (installation/setup.sh downloads it once).
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
if (existsSync(CHROME)) Config.setBrowserExecutable(CHROME);
Config.setVideoImageFormat('jpeg');
// Tag and encode output as Rec.709 (limited range), the standard every editor and platform assumes.
// Remotion's default writes BT.601 full range, which editors and social platforms read as Rec.709 and shift saturated colours.
Config.setColorSpace('bt709');
