import fs from 'fs/promises';
import path from 'path';
import { NextRequest, NextResponse } from 'next/server';

const SAFE_SEGMENT = /^[a-zA-Z0-9._-]+$/;

const CONTENT_TYPES: Record<string, string> = {
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.webp': 'image/webp',
    '.mp4': 'video/mp4',
    '.webm': 'video/webm',
    '.vtt': 'text/vtt; charset=utf-8',
};

export async function GET(request: NextRequest) {
    const course = request.nextUrl.searchParams.get('course') || '';
    const lesson = request.nextUrl.searchParams.get('lesson') || '';
    const assetId = request.nextUrl.searchParams.get('asset') || '';
    if (![course, lesson, assetId].every((value) => SAFE_SEGMENT.test(value))) {
        return NextResponse.json({ error: 'Invalid guide asset reference.' }, { status: 400 });
    }

    const coursesRoot = process.env.TECHLINGO_COURSES_ROOT
        ? path.resolve(process.env.TECHLINGO_COURSES_ROOT)
        : path.resolve(process.cwd(), '../courses');
    const lessonRoot = path.resolve(coursesRoot, course, 'materials-v2', 'guides', lesson);
    try {
        const guide = JSON.parse(await fs.readFile(path.join(lessonRoot, 'guide.json'), 'utf-8'));
        const asset = guide.assets?.find((item: { asset_id?: string }) => item.asset_id === assetId);
        if (!asset?.local_path) return NextResponse.json({ error: 'Asset is not rendered locally.' }, { status: 404 });
        const assetPath = path.resolve(lessonRoot, asset.local_path);
        if (!assetPath.startsWith(`${lessonRoot}${path.sep}`)) {
            return NextResponse.json({ error: 'Invalid asset path.' }, { status: 400 });
        }
        const bytes = await fs.readFile(assetPath);
        return new NextResponse(new Uint8Array(bytes), {
            headers: {
                'Content-Type': CONTENT_TYPES[path.extname(assetPath).toLowerCase()] || 'application/octet-stream',
                'Cache-Control': 'no-store',
                'X-Content-Type-Options': 'nosniff',
            },
        });
    } catch {
        return NextResponse.json({ error: 'Guide asset not found.' }, { status: 404 });
    }
}
