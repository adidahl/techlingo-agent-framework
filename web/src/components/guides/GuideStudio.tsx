'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import { Scene3D } from './Scene3D';
import { AuthorWorkspace, GuideAsset, GuideBlock, LearningGuide, PlanDecision, GuideStatus } from './types';
import styles from './GuideStudio.module.css';

interface Props {
    courses: string[];
    course: string | null;
    decisions: PlanDecision[];
    lesson: string | null;
    guide: LearningGuide | null;
    authorWorkspace: AuthorWorkspace;
    mediaBaseUrl?: string;
}

function text(value: unknown): string {
    return typeof value === 'string' ? value : '';
}

function rich(value: unknown) {
    return text(value).split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g).filter(Boolean).map((part, index) => {
        if (part.startsWith('**') && part.endsWith('**')) return <strong key={index}>{part.slice(2, -2)}</strong>;
        if (part.startsWith('*') && part.endsWith('*')) return <em key={index}>{part.slice(1, -1)}</em>;
        if (part.startsWith('`') && part.endsWith('`')) return <code key={index}>{part.slice(1, -1)}</code>;
        return part;
    });
}

function resolveAsset(baseUrl: string, asset?: GuideAsset): string | null {
    if (asset?.object_key && baseUrl) return `${baseUrl.replace(/\/$/, '')}/${asset.object_key}`;
    return asset?.preview_url || null;
}

function SafeVideo({ src, poster, captions, fallback, transcript }: { src: string | null; poster: string | null; captions: string | null; fallback: string; transcript: string }) {
    const [failed, setFailed] = useState(false);
    return <>
        {src && !failed
            ? <video controls preload="metadata" src={src} poster={poster || undefined} onError={() => setFailed(true)}>
                {captions && <track default kind="captions" srcLang="en" label="English" src={captions} />}
            </video>
            : poster
                // App-owned local previews and published poster URLs are safe to render without optimization.
                // eslint-disable-next-line @next/next/no-img-element
                ? <img className={styles.mediaImage} src={poster} alt="Animation poster" />
                : <div className={styles.mediaFallback}>{rich(fallback)}</div>}
        <details><summary>Read transcript</summary><p>{rich(transcript)}</p></details>
    </>;
}

function SafeImage({ src, alt, fallback }: { src: string | null; alt: string; fallback: string }) {
    const [failed, setFailed] = useState(false);
    if (!src || failed) return <div className={styles.mediaFallback}>{rich(fallback)}</div>;
    // Dynamic MinIO object keys intentionally bypass Next's build-time image optimizer.
    // eslint-disable-next-line @next/next/no-img-element
    return <img className={styles.mediaImage} src={src} alt={alt} loading="lazy" onError={() => setFailed(true)} />;
}

interface ReaderPage {
    key: string;
    kind: string;
    blocks: GuideBlock[];
}

function readerPages(guide: LearningGuide): ReaderPage[] {
    const pages: ReaderPage[] = [{ key: 'cover', kind: 'cover', blocks: [] }];
    for (let index = 0; index < guide.blocks.length; index += 1) {
        const block = guide.blocks[index];
        if (block.type === 'heading' && guide.blocks[index + 1]?.type === 'paragraph') {
            pages.push({ key: block.block_id, kind: 'intro', blocks: [block, guide.blocks[index + 1]] });
            index += 1;
            continue;
        }
        pages.push({ key: block.block_id, kind: block.type, blocks: [block] });
    }
    return pages;
}

function conceptLabels(guide: LearningGuide): string[] {
    const labels = guide.blocks.flatMap((block) => {
        if (block.type === 'definition') return [text(block.term)];
        if (block.type === 'example') return [text(block.title)];
        return [];
    }).filter(Boolean);
    return labels.length ? labels.slice(0, 3) : guide.concept_ids.slice(0, 3).map((item) => item.replaceAll('-', ' '));
}

function ConceptSignal() {
    return <div className={styles.conceptSignal} aria-hidden="true"><span /><span /><span /></div>;
}

function TokenPrediction() {
    return <div className={styles.tokenPrediction} role="img" aria-label="The model predicts puppy as a more likely next token than cat or skateboard after the phrase When my dog was a">
        <p>When my dog was a <strong>…</strong></p>
        <div><span style={{ '--probability': '82%' } as React.CSSProperties}><strong>puppy</strong><small>most likely</small></span></div>
        <div><span style={{ '--probability': '34%' } as React.CSSProperties}><strong>cat</strong><small>possible</small></span></div>
        <div><span style={{ '--probability': '8%' } as React.CSSProperties}><strong>skateboard</strong><small>unlikely</small></span></div>
    </div>;
}

function GuideBlockView({
    block,
    assets,
    mediaBaseUrl,
    activeScene,
    theme,
    onActivateScene,
}: {
    block: GuideBlock;
    assets: Map<string, GuideAsset>;
    mediaBaseUrl: string;
    activeScene: string | null;
    theme: 'light' | 'dark';
    onActivateScene: (sceneId: string, blockId: string) => void;
}) {
    if (block.type === 'heading') return <div className={styles.chapterIntro}><p>Start here</p><h2>{rich(block.text)}</h2></div>;
    if (block.type === 'paragraph') return <p className={styles.chapterLede}>{rich(block.text)}</p>;
    if (block.type === 'definition') return <section className={styles.conceptLayout}>
        <div className={styles.conceptCopy}><p>Core idea</p><h2>{rich(block.term)}</h2><div>{rich(block.definition)}</div></div>
        <div className={styles.conceptVisual}><ConceptSignal /></div>
    </section>;
    if (block.type === 'example') return <section className={styles.conceptLayout}>
        <div className={styles.conceptCopy}><p>See it in practice</p><h2>{rich(block.title)}</h2><div>{rich(block.text)}</div></div>
        <div className={styles.conceptVisual}>{text(block.title).toLowerCase().includes('token') ? <TokenPrediction /> : <ConceptSignal />}</div>
    </section>;
    if (block.type === 'callout') return <aside className={styles.focusStatement}><p>Worth noticing</p><h2>{rich(block.title)}</h2><div>{rich(block.text)}</div></aside>;
    if (block.type === 'steps') return <section className={styles.focusStatement}><p>Step by step</p><h2>{rich(block.title)}</h2><ol className={styles.stepList}>{(block.items as string[]).map((item) => <li key={item}>{rich(item)}</li>)}</ol></section>;
    if (block.type === 'comparison') return <section className={styles.focusStatement}><p>Compare</p><h2>{text(block.caption)}</h2><div className={styles.tableWrap}><table><thead><tr>{(block.columns as string[]).map((item) => <th key={item}>{item}</th>)}</tr></thead><tbody>{(block.rows as string[][]).map((row, index) => <tr key={index}>{row.map((item, cell) => <td key={cell}>{item}</td>)}</tr>)}</tbody></table></div></section>;
    if (block.type === 'summary') return <section className={styles.summary}><p>Before you try it</p><h2>{rich(block.title)}</h2><ul>{(block.points as string[]).map((item) => <li key={item}>{rich(item)}</li>)}</ul></section>;
    if (block.type === 'reveal') return <section className={styles.reveal}><div><p>Move through it</p><h2>{rich(block.title)}</h2><div>{rich(block.intro)}</div></div><div>{(block.steps as Array<{ label: string; text: string }>).map((step) => <details key={step.label}><summary>{rich(step.label)}</summary><p>{rich(step.text)}</p></details>)}</div></section>;
    if (block.type === 'uml') return <section className={styles.visual}><p className={styles.chapterKicker}>The complete picture</p><h2>{text(block.title)}</h2><ol className={styles.nodeFlow}>{(block.nodes as Array<{ id: string; label: string }>).map((node) => <li key={node.id}>{node.label}</li>)}</ol><p className={styles.visualDescription}>{text(block.alt)}</p></section>;
    if (block.type === 'interactive_3d') {
        const poster = assets.get(text(block.fallback_asset_id));
        return <section className={styles.visual}><p className={styles.chapterKicker}>Interactive model</p><h2>{text(block.title)}</h2><Scene3D block={block as never} active={activeScene === block.scene_id} theme={theme} poster={resolveAsset(mediaBaseUrl, poster)} onActivate={() => onActivateScene(text(block.scene_id), block.block_id)} /></section>;
    }
    if (block.type === 'manim_clip') {
        const asset = assets.get(text(block.asset_id));
        const poster = assets.get(text(block.poster_asset_id));
        const captions = assets.get(text(block.captions_asset_id));
        return <section className={styles.visual}><p className={styles.chapterKicker}>Animated explanation</p><h2>{rich(block.title)}</h2><SafeVideo src={resolveAsset(mediaBaseUrl, asset)} poster={resolveAsset(mediaBaseUrl, poster)} captions={resolveAsset(mediaBaseUrl, captions)} fallback={text(block.fallback_text)} transcript={text(block.transcript)} /></section>;
    }
    if (block.type === 'media') {
        const asset = assets.get(text(block.asset_id));
        return <figure className={styles.visual}><p className={styles.chapterKicker}>Visual example</p><h2>{rich(block.title)}</h2><SafeImage src={resolveAsset(mediaBaseUrl, asset)} alt={text(block.alt)} fallback={text(block.fallback_text)} /><figcaption>{rich(block.caption || block.title)}</figcaption></figure>;
    }
    return null;
}

export function GuideStudio({ courses, course, decisions, lesson, guide, authorWorkspace, mediaBaseUrl = '' }: Props) {
    const [device, setDevice] = useState<'phone' | 'tablet' | 'desktop'>('phone');
    const [theme, setTheme] = useState<'light' | 'dark'>('light');
    const [surface, setSurface] = useState<'learner' | 'author'>('learner');
    const [activeScene, setActiveScene] = useState<string | null>(null);
    const [status, setStatus] = useState<GuideStatus>('not_seen');
    const [currentPage, setCurrentPage] = useState(0);
    const touchStart = useRef<number | null>(null);
    const assets = useMemo(() => new Map(guide?.assets.map((asset) => [asset.asset_id, asset]) || []), [guide]);
    const pages = useMemo(() => guide ? readerPages(guide) : [], [guide]);
    const selectedDecision = useMemo(
        () => decisions.find((decision) => decision.base_lesson_import_key === lesson) || null,
        [decisions, lesson],
    );

    useEffect(() => {
        if (!guide) return;
        const saved = window.localStorage.getItem(`techlingo-guide:${guide.guide_key}`) as GuideStatus | null;
        const update = window.setTimeout(() => {
            const next = !saved || saved === 'not_seen' ? 'started' : saved;
            setStatus(next);
            window.localStorage.setItem(`techlingo-guide:${guide.guide_key}`, next);
            if (next === 'started' && saved !== 'started') {
                window.dispatchEvent(new CustomEvent('guide_opened', { detail: {
                    guide_key: guide.guide_key,
                    base_lesson_import_key: guide.base_lesson_import_key,
                    unit_import_key: guide.covered_unit_import_keys[0],
                    occurred_at: new Date().toISOString(),
                } }));
            }
        }, 0);
        return () => window.clearTimeout(update);
    }, [guide]);

    useEffect(() => {
        if (!guide) return;
        const saved = Number(window.localStorage.getItem(`techlingo-guide-page:${guide.guide_key}`));
        setCurrentPage(Number.isInteger(saved) && saved >= 0 ? Math.min(saved, Math.max(0, pages.length - 1)) : 0);
        setActiveScene(null);
    }, [guide, pages.length]);

    const movePage = (delta: number) => {
        setCurrentPage((value) => {
            const next = Math.max(0, Math.min(pages.length - 1, value + delta));
            if (guide) window.localStorage.setItem(`techlingo-guide-page:${guide.guide_key}`, String(next));
            return next;
        });
        setActiveScene(null);
    };

    const goToPage = (next: number) => {
        const resolved = Math.max(0, Math.min(pages.length - 1, next));
        if (guide) window.localStorage.setItem(`techlingo-guide-page:${guide.guide_key}`, String(resolved));
        setCurrentPage(resolved);
        setActiveScene(null);
    };

    useEffect(() => {
        if (surface !== 'learner' || pages.length < 2) return;
        const onKeyDown = (event: KeyboardEvent) => {
            if (event.key === 'ArrowRight') movePage(1);
            if (event.key === 'ArrowLeft') movePage(-1);
        };
        window.addEventListener('keydown', onKeyDown);
        return () => window.removeEventListener('keydown', onKeyDown);
    }, [guide, pages.length, surface]);

    const transition = (next: GuideStatus) => {
        if (!guide) return;
        const resolved = next === 'skipped' && (status === 'completed' || status === 'skipped') ? status : next;
        if (resolved === status) return;
        setStatus(resolved);
        window.localStorage.setItem(`techlingo-guide:${guide.guide_key}`, resolved);
        const eventName = resolved === 'completed' ? 'guide_completed' : resolved === 'skipped' ? 'guide_skipped' : 'guide_opened';
        window.dispatchEvent(new CustomEvent(eventName, { detail: {
            guide_key: guide.guide_key,
            base_lesson_import_key: guide.base_lesson_import_key,
            unit_import_key: guide.covered_unit_import_keys[0],
            occurred_at: new Date().toISOString(),
        } }));
    };

    const startLevel = () => {
        if (!guide) return;
        transition('completed');
        window.dispatchEvent(new CustomEvent('guide_quiz_started', { detail: {
            guide_key: guide.guide_key,
            base_lesson_import_key: guide.base_lesson_import_key,
            unit_import_key: guide.covered_unit_import_keys[0],
            occurred_at: new Date().toISOString(),
        } }));
    };

    const activateScene = (sceneId: string, blockId: string) => {
        if (!guide) return;
        setActiveScene(sceneId);
        window.dispatchEvent(new CustomEvent('guide_block_interacted', { detail: {
            guide_key: guide.guide_key,
            base_lesson_import_key: guide.base_lesson_import_key,
            unit_import_key: guide.covered_unit_import_keys[0],
            block_id: blockId,
            occurred_at: new Date().toISOString(),
        } }));
    };

    const navigate = (nextCourse: string, nextLesson?: string) => {
        const params = new URLSearchParams({ course: nextCourse });
        if (nextLesson) params.set('lesson', nextLesson);
        window.location.href = `/guides?${params.toString()}`;
    };

    return (
        <div className={styles.studio} data-theme={theme}>
            <aside className={styles.sidebar}>
                <div className={styles.brand}>Techlingo <span>Guide Studio</span></div>
                <label className={styles.field}>Course
                    <select value={course || ''} onChange={(event) => navigate(event.target.value)}>
                        <option value="" disabled>Select a course</option>
                        {courses.map((item) => <option key={item}>{item}</option>)}
                    </select>
                </label>
                <nav className={styles.lessonList} aria-label="Guide plan">
                    {decisions.map((decision) => (
                        <button
                            type="button"
                            key={decision.base_lesson_import_key}
                            className={lesson === decision.base_lesson_import_key ? styles.lessonActive : ''}
                            onClick={() => course && navigate(course, decision.base_lesson_import_key)}
                        >
                            <span>{decision.base_lesson_import_key.replaceAll('-', ' ')}</span>
                            <small data-state={decision.decision}>{decision.decision}</small>
                        </button>
                    ))}
                </nav>
            </aside>
            <main className={styles.workspace}>
                <header className={styles.toolbar}>
                    <div className={styles.toolbarGroup}>
                        <div className={styles.segmented} aria-label="Studio surface">
                            {(['learner', 'author'] as const).map((value) => (
                                <button type="button" key={value} aria-pressed={surface === value} onClick={() => setSurface(value)}>{value}</button>
                            ))}
                        </div>
                        {surface === 'learner' && <div className={styles.segmented} aria-label="Preview width">
                            {(['phone', 'tablet', 'desktop'] as const).map((value) => (
                                <button type="button" key={value} aria-pressed={device === value} onClick={() => setDevice(value)}>{value}</button>
                            ))}
                        </div>}
                    </div>
                    <button type="button" className={styles.themeButton} onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>
                        {theme === 'light' ? 'Dark preview' : 'Light preview'}
                    </button>
                </header>
                {!course && <section className={styles.empty}><h1>Select a course workspace</h1><p>Guide plans appear here after running <code>course guides plan</code>.</p></section>}
                {surface === 'learner' && course && lesson && !guide && <section className={styles.empty}><h1>No built guide yet</h1><p>This lesson is skipped or its selected guide is still pending generation.</p></section>}
                {surface === 'learner' && guide && (
                    <div className={`${styles.previewFrame} ${styles[device]}`}>
                        <article className={styles.reader} data-page-kind={pages[currentPage]?.kind || 'cover'}>
                            <nav className={styles.readerNav}>
                                <span>Techlingo · {guide.title}</span>
                                <span>{currentPage + 1} / {pages.length}</span>
                                <button type="button" aria-label="Skip guide for now" onClick={() => transition('skipped')}>Skip</button>
                            </nav>
                            <div className={styles.progress} aria-hidden="true"><span style={{ width: `${((currentPage + 1) / pages.length) * 100}%` }} /></div>
                            <div
                                className={styles.readerStage}
                                key={pages[currentPage]?.key}
                                onTouchStart={(event) => {
                                    const target = event.target;
                                    if (target instanceof Element && target.closest('button, a, input, select, textarea, canvas, video, details')) return;
                                    touchStart.current = event.changedTouches[0]?.clientX ?? null;
                                }}
                                onTouchEnd={(event) => {
                                    if (touchStart.current === null) return;
                                    const delta = touchStart.current - (event.changedTouches[0]?.clientX ?? touchStart.current);
                                    touchStart.current = null;
                                    if (Math.abs(delta) >= 54) movePage(delta > 0 ? 1 : -1);
                                }}
                            >
                                {currentPage === 0 ? <section className={styles.coverPage}>
                                    <div className={styles.coverCopy}>
                                        <p>{guide.estimated_duration_minutes} min · {pages.length} chapters · {status.replace('_', ' ')}</p>
                                        <h1>{guide.title}</h1>
                                        <div>{guide.objective}</div>
                                    </div>
                                    <div className={styles.coverVisual} aria-hidden="true">
                                        <div>{conceptLabels(guide).map((label) => <span key={label}>{label}</span>)}</div>
                                    </div>
                                </section> : <section className={styles.chapterPage}>
                                    {pages[currentPage].blocks.map((block) => <GuideBlockView
                                        key={block.block_id}
                                        block={block}
                                        assets={assets}
                                        mediaBaseUrl={mediaBaseUrl}
                                        activeScene={activeScene}
                                        theme={theme}
                                        onActivateScene={activateScene}
                                    />)}
                                </section>}
                            </div>
                            <footer className={styles.deckControls}>
                                <button type="button" onClick={() => movePage(-1)} disabled={currentPage === 0}>Back</button>
                                <div className={styles.pageDots} aria-label={`Chapter ${currentPage + 1} of ${pages.length}`}>
                                    {pages.map((page, index) => <button key={page.key} type="button" aria-label={`Go to chapter ${index + 1}`} aria-current={index === currentPage ? 'step' : undefined} onClick={() => goToPage(index)} />)}
                                </div>
                                {currentPage === pages.length - 1
                                    ? <button type="button" className={styles.startButton} onClick={startLevel}>Start Level 1</button>
                                    : <button type="button" className={styles.nextButton} onClick={() => movePage(1)}>Next</button>}
                            </footer>
                        </article>
                    </div>
                )}
                {surface === 'author' && course && selectedDecision && (
                    <div className={styles.authorWorkspace}>
                        <header className={styles.authorHero}>
                            <div><p>Planner decision</p><h1>{selectedDecision.base_lesson_import_key.replaceAll('-', ' ')}</h1></div>
                            <span data-decision={selectedDecision.decision}>{selectedDecision.decision}</span>
                        </header>
                        <section className={styles.authorGrid}>
                            <article className={styles.auditCard}>
                                <p className={styles.eyebrow}>Learning need</p>
                                <ul>{selectedDecision.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
                                <div className={styles.chips}>{selectedDecision.concept_ids.map((concept) => <span key={concept}>{concept}</span>)}</div>
                            </article>
                            <article className={styles.auditCard}>
                                <p className={styles.eyebrow}>Planner evidence</p>
                                <dl className={styles.metrics}>
                                    {Object.entries(selectedDecision.evidence).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{Math.round(value)}</dd></div>)}
                                </dl>
                            </article>
                        </section>
                        <section className={styles.auditSection}>
                            <header><div><p className={styles.eyebrow}>Candidates</p><h2>Three distinct drafts</h2></div><p>{authorWorkspace.judgement?.rationale || 'Build this lesson to populate judge results.'}</p></header>
                            <div className={styles.draftGrid}>
                                {authorWorkspace.drafts.map((draft) => {
                                    const score = authorWorkspace.judgement?.scores.find((item) => item.variant === draft.variant);
                                    const selected = guide?.review?.selected_variant === draft.variant;
                                    return <article key={draft.variant} className={styles.draftCard} data-selected={selected}>
                                        <header><span>Draft {draft.variant.toUpperCase()}</span>{selected && <strong>Shipping</strong>}</header>
                                        <h3>{draft.title}</h3>
                                        <p>{draft.estimated_duration_minutes} min · {draft.blocks.length} blocks · score {score?.total ?? '—'}</p>
                                        <div className={styles.chips}>{Array.from(new Set(draft.blocks.map((block) => block.type))).map((type) => <span key={type}>{type.replaceAll('_', ' ')}</span>)}</div>
                                        <code>python main.py course guides select-draft courses/{course} --lesson {lesson} --variant {draft.variant}</code>
                                    </article>;
                                })}
                                {!authorWorkspace.drafts.length && <p>No draft artifacts yet. Build this selected lesson first.</p>}
                            </div>
                        </section>
                        {guide && <section className={styles.auditSection}>
                            <header><div><p className={styles.eyebrow}>Publication</p><h2>Blocks and assets</h2></div><p>{guide.assets.filter((asset) => asset.status === 'published').length}/{guide.assets.length} assets published</p></header>
                            <div className={styles.blockList}>{guide.blocks.map((block) => <div key={block.block_id}><span>{block.block_id}</span><small>{block.type}{block.pinned ? ' · pinned' : ''}</small><code>python main.py course guides edit-block courses/{course} --lesson {lesson} --block {block.block_id}</code></div>)}</div>
                        </section>}
                    </div>
                )}
            </main>
        </div>
    );
}
