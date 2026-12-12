import fs from 'fs/promises';
import path from 'path';
import { GuideStudio } from '@/components/guides/GuideStudio';
import { AuthorWorkspace, GuideDraft, GuideJudgement, LearningGuide, PlanDecision } from '@/components/guides/types';

export const dynamic = 'force-dynamic';

async function directories(root: string): Promise<string[]> {
    try {
        return (await fs.readdir(root, { withFileTypes: true }))
            .filter((entry) => entry.isDirectory())
            .map((entry) => entry.name)
            .sort();
    } catch {
        return [];
    }
}

export default async function GuidesPage({ searchParams }: { searchParams: Promise<{ course?: string; lesson?: string }> }) {
    const query = await searchParams;
    const coursesRoot = process.env.TECHLINGO_COURSES_ROOT
        ? path.resolve(process.env.TECHLINGO_COURSES_ROOT)
        : path.resolve(process.cwd(), '../courses');
    const courseNames = await directories(coursesRoot);
    const course = query.course && courseNames.includes(query.course) ? query.course : null;
    let decisions: PlanDecision[] = [];
    let lesson: string | null = null;
    let guide: LearningGuide | null = null;
    let authorWorkspace: AuthorWorkspace = { drafts: [], judgement: null };
    if (course) {
        const root = path.join(coursesRoot, course, 'materials-v2');
        try {
            const plan = JSON.parse(await fs.readFile(path.join(root, 'guide-plan.json'), 'utf-8'));
            decisions = plan.decisions || [];
            const knownLessons = new Set(decisions.map((item) => item.base_lesson_import_key));
            lesson = query.lesson && knownLessons.has(query.lesson) ? query.lesson : decisions.find((item) => item.decision === 'guide')?.base_lesson_import_key || null;
            if (lesson) {
                const lessonRoot = path.join(root, 'guides', lesson);
                try {
                    const loadedGuide = JSON.parse(await fs.readFile(path.join(lessonRoot, 'guide.json'), 'utf-8')) as LearningGuide;
                    guide = {
                        ...loadedGuide,
                        assets: loadedGuide.assets.map((asset) => ({
                            ...asset,
                            preview_url: asset.local_path
                                ? `/api/guides/assets?course=${encodeURIComponent(course)}&lesson=${encodeURIComponent(lesson!)}&asset=${encodeURIComponent(asset.asset_id)}`
                                : null,
                        })),
                    };
                } catch {
                    guide = null;
                }
                const drafts = await Promise.all((['a', 'b', 'c'] as const).map(async (variant) => {
                    try {
                        return JSON.parse(await fs.readFile(path.join(lessonRoot, 'drafts', `${variant}.json`), 'utf-8')) as GuideDraft;
                    } catch {
                        return null;
                    }
                }));
                let judgement: GuideJudgement | null = null;
                try {
                    judgement = JSON.parse(await fs.readFile(path.join(lessonRoot, 'judgement.json'), 'utf-8'));
                } catch {
                    judgement = null;
                }
                authorWorkspace = { drafts: drafts.filter((item): item is GuideDraft => item !== null), judgement };
            }
        } catch {
            decisions = [];
        }
    }
    return (
        <GuideStudio
            courses={courseNames}
            course={course}
            decisions={decisions}
            lesson={lesson}
            guide={guide}
            authorWorkspace={authorWorkspace}
            mediaBaseUrl={process.env.NEXT_PUBLIC_TECHLINGO_MEDIA_BASE_URL}
        />
    );
}
