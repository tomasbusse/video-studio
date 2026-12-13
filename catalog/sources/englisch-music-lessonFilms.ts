// Long lesson films on YouTube (Simmonds channel): the song film (song + rule at the board + James, about 4–5 minutes)
// and, for some songs, a lecture (the singer explains the grammar at the board, about 2½ minutes, no song).
// Hand-kept list: the upload queue is videos/_youtube-queue/long/<slug>/ (upload-result.json holds videoId and publishAt).
// Not part of youtubeFilms.json, which is generated from the song-film queue.
import { released } from "./youtubeFilms";

export interface LessonFilm {
  slug: string;
  videoId: string;
  /** Site title of the film (the YouTube title without emoji and level). */
  title: string;
  /** The song the film belongs to (a lecture belongs to its song but does not play it). */
  song: string;
  /** Language of the spoken explanations. */
  language: "de" | "en" | "fr" | "it" | "es" | "pt";
  level: string;
  grammar: string;
  durationSec: number;
  yourTurn: string;
  /** Own-hosted 16:9 poster, so nothing loads from YouTube before the visitor presses play. */
  poster: string;
  /** Scheduled release on YouTube, UTC. The site shows the film from then on (plus the song films' grace time). */
  publishAt: string;
  /** The song page that also shows the film. */
  songSlug?: string;
  /** The film's own page on englisch.music, /videos/<page>, shared by its language versions: they show as one card (the searched term, e.g. "present-continuous-song"). */
  page?: string;
  /** The film's 9:16 Short on YouTube, pointing to this film. */
  shortId?: string;
  /** A lecture: the singer explains the grammar at the board and no song plays. Left out for a song film. */
  kind?: "lecture";
}

export const LESSON_FILMS: LessonFilm[] = [
  {
    slug: "while-the-coffees-brewing-lesson-de",
    videoId: "hpnbklj2ShY",
    title: "Present Continuous Song: am / is / are + -ing einfach erklärt",
    song: "While the Coffee's Brewing",
    language: "de",
    level: "A2",
    grammar: "Present Continuous",
    durationSec: 290,
    yourTurn: "Right now, I'm …",
    poster: "/films/lesson/while-the-coffees-brewing-lesson-de.jpg",
    publishAt: "2026-11-15T18:21:00Z",
    songSlug: "while-the-coffees-brewing",
    page: "present-continuous-song",
  },
  {
    slug: "while-the-coffees-brewing-lesson-pt",
    videoId: "UhwJecaA4i4",
    title: "Present Continuous: am / is / are + -ing explicado com música",
    song: "While the Coffee's Brewing",
    language: "pt",
    level: "A2",
    grammar: "Present Continuous",
    durationSec: 288,
    yourTurn: "Right now, I'm …",
    poster: "/films/lesson/while-the-coffees-brewing-lesson-pt.jpg",
    publishAt: "2026-11-15T19:22:00Z",
    songSlug: "while-the-coffees-brewing",
    page: "present-continuous-song",
  },
  {
    slug: "while-the-coffees-brewing-lesson-it",
    videoId: "hFmHqSQTs1s",
    title: "Present Continuous: am / is / are + -ing spiegato con una canzone",
    song: "While the Coffee's Brewing",
    language: "it",
    level: "A2",
    grammar: "Present Continuous",
    durationSec: 285,
    yourTurn: "Right now, I'm …",
    poster: "/films/lesson/while-the-coffees-brewing-lesson-it.jpg",
    publishAt: "2026-11-15T19:35:00Z",
    songSlug: "while-the-coffees-brewing",
    page: "present-continuous-song",
  },
  {
    slug: "by-the-time-the-morning-comes-lesson-en",
    videoId: "IUrh8lIhh2A",
    title: "Future Perfect Tense Song: Will Have Done, Will Have Been Doing",
    song: "By the Time the Morning Comes",
    language: "en",
    level: "B2–C1",
    grammar: "Future Perfect",
    durationSec: 268,
    yourTurn: "By tonight, I'll have …",
    poster: "/films/lesson/by-the-time-the-morning-comes-lesson-en.jpg",
    // uploaded for 2026-11-15T19:01Z; YouTube showed it rescheduled to the next day's 15:00 UTC slot (checked 2026-11-15 19:16Z)
    publishAt: "2026-11-16T15:00:00Z",
    page: "future-perfect-song",
  },
  {
    slug: "while-the-coffees-brewing-lesson-en",
    videoId: "5zWyY_8VMMs",
    title: "Present Continuous Tense Song: I Make or I'm Making?",
    song: "While the Coffee's Brewing",
    language: "en",
    level: "A2",
    grammar: "Present Continuous",
    durationSec: 291,
    yourTurn: "Right now, I'm …",
    poster: "/films/lesson/while-the-coffees-brewing-lesson-en.jpg",
    publishAt: "2026-11-20T13:00:00Z",
    songSlug: "while-the-coffees-brewing",
    page: "present-continuous-song",
  },
  {
    slug: "thats-what-i-do-lesson-pt",
    videoId: "kKRDr9PIJB8",
    title: "Adverbs of Frequency em inglês com música: I Always Wake ou I Wake Always? Simple Present",
    song: "That's What I Do",
    language: "pt",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 253,
    yourTurn: "I always …",
    poster: "/films/lesson/thats-what-i-do-lesson-pt.jpg",
    publishAt: "2026-11-22T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "adverbs-of-frequency-song",
    shortId: "6S9aynKo7o4",
  },
  {
    slug: "thats-what-i-do-lesson-es",
    videoId: "z9K6qlrozok",
    title: "Adverbs of Frequency en inglés: canción: ¿I Always Wake o I Wake Always? Present Simple",
    song: "That's What I Do",
    language: "es",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 253,
    yourTurn: "I always …",
    poster: "/films/lesson/thats-what-i-do-lesson-es.jpg",
    publishAt: "2026-11-22T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "adverbs-of-frequency-song",
    shortId: "iC4EFSAhMmk",
  },
  {
    slug: "thats-what-i-do-lesson-it",
    videoId: "EHthLF2DJgA",
    title: "Adverbs of Frequency in canzone: I Always Wake o I Wake Always? Present Simple",
    song: "That's What I Do",
    language: "it",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 252,
    yourTurn: "I always …",
    poster: "/films/lesson/thats-what-i-do-lesson-it.jpg",
    publishAt: "2026-11-22T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "adverbs-of-frequency-song",
    shortId: "1LWsr0qZqT4",
  },
  {
    slug: "thats-what-i-do-lesson-fr",
    videoId: "Jb-Jd6_1RSw",
    title: "Adverbs of Frequency en chanson: I Always Wake ou I Wake Always ? Présent simple",
    song: "That's What I Do",
    language: "fr",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 255,
    yourTurn: "I always …",
    poster: "/films/lesson/thats-what-i-do-lesson-fr.jpg",
    publishAt: "2026-11-22T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "adverbs-of-frequency-song",
    shortId: "G-tw-q738E8",
  },
  {
    slug: "thats-what-i-do-lesson-de",
    videoId: "nXfKGOXPvZc",
    title: "Häufigkeitsadverbien-Song: I Always Wake oder I Wake Always? Simple Present",
    song: "That's What I Do",
    language: "de",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 249,
    yourTurn: "I always …",
    poster: "/films/lesson/thats-what-i-do-lesson-de.jpg",
    publishAt: "2026-11-22T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "adverbs-of-frequency-song",
    shortId: "xPM7hno-kww",
  },
  {
    slug: "thats-what-i-do-lesson-en",
    videoId: "a9BqnJXyVdU",
    title: "Adverbs of Frequency Song: I Always Wake or I Wake Always? Present Simple",
    song: "That's What I Do",
    language: "en",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 242,
    yourTurn: "I always …",
    poster: "/films/lesson/thats-what-i-do-lesson-en.jpg",
    publishAt: "2026-11-22T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "adverbs-of-frequency-song",
    shortId: "1wwuqepelG0",
  },
  {
    slug: "thats-what-i-do-lecture-pt",
    videoId: "tOBwaPhwjMs",
    title: "Present Simple em inglês explicado em 3 minutos: regras, exemplos e quiz",
    song: "That's What I Do",
    language: "pt",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 152,
    yourTurn: "Every morning, I …",
    poster: "/films/lesson/thats-what-i-do-lecture-pt.jpg",
    publishAt: "2026-11-24T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "present-simple-lesson",
    shortId: "jzeUa3_SkzM",
    kind: "lecture",
  },
  {
    slug: "thats-what-i-do-lecture-es",
    videoId: "4_JRSu6Tfes",
    title: "Present Simple en inglés explicado en 3 minutos: reglas, ejemplos y quiz",
    song: "That's What I Do",
    language: "es",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 151,
    yourTurn: "Every morning, I …",
    poster: "/films/lesson/thats-what-i-do-lecture-es.jpg",
    publishAt: "2026-11-24T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "present-simple-lesson",
    shortId: "KvcXqomKxec",
    kind: "lecture",
  },
  {
    slug: "thats-what-i-do-lecture-it",
    videoId: "HfLSq85xN8o",
    title: "Present Simple in inglese spiegato in 3 minuti: regole, esempi e quiz",
    song: "That's What I Do",
    language: "it",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 160,
    yourTurn: "Every morning, I …",
    poster: "/films/lesson/thats-what-i-do-lecture-it.jpg",
    publishAt: "2026-11-24T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "present-simple-lesson",
    shortId: "bn4lYsX90lQ",
    kind: "lecture",
  },
  {
    slug: "thats-what-i-do-lecture-fr",
    videoId: "ylQ3kPwCWNY",
    title: "Present Simple en anglais expliqué en 3 minutes : règles, exemples & quiz",
    song: "That's What I Do",
    language: "fr",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 159,
    yourTurn: "Every morning, I …",
    poster: "/films/lesson/thats-what-i-do-lecture-fr.jpg",
    publishAt: "2026-11-24T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "present-simple-lesson",
    shortId: "Rx6NjraTKHQ",
    kind: "lecture",
  },
  {
    slug: "thats-what-i-do-lecture-de",
    videoId: "8LQTDsf4fZU",
    title: "Simple Present in 3 Minuten einfach erklärt: Regeln, Beispiele & Quiz",
    song: "That's What I Do",
    language: "de",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 156,
    yourTurn: "Every morning, I …",
    poster: "/films/lesson/thats-what-i-do-lecture-de.jpg",
    publishAt: "2026-11-24T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "present-simple-lesson",
    shortId: "bfOmtsHbFOI",
    kind: "lecture",
  },
  {
    slug: "thats-what-i-do-lecture-en",
    videoId: "sSRnE0QDzw0",
    title: "Present Simple Tense Explained in 3 Minutes: Rules, Examples & Quiz",
    song: "That's What I Do",
    language: "en",
    level: "A2",
    grammar: "Present Simple",
    durationSec: 149,
    yourTurn: "Every morning, I …",
    poster: "/films/lesson/thats-what-i-do-lecture-en.jpg",
    publishAt: "2026-11-24T12:00:00Z",
    songSlug: "thats-what-i-do",
    page: "present-simple-lesson",
    shortId: "_AQ1vnxwS5c",
    kind: "lecture",
  },
];

/** Every released lesson film, newest first. */
export function releasedLessonFilms(now: Date = new Date(), films: LessonFilm[] = LESSON_FILMS): LessonFilm[] {
  return films
    .filter((film) => released(film.publishAt, now))
    .sort((a, b) => b.publishAt.localeCompare(a.publishAt));
}

/** The released films that play their song (no lectures), newest first: what a song page and the home page show. */
function releasedSongFilms(now: Date, films: LessonFilm[]): LessonFilm[] {
  return releasedLessonFilms(now, films).filter((film) => film.kind !== "lecture");
}

/** Of one film's versions (newest first): the one explained in the page's language, else the English one, else the first one made. */
function versionForLocale(versions: LessonFilm[], locale: string): LessonFilm | undefined {
  return (
    versions.find((film) => film.language === locale) ??
    versions.find((film) => film.language === "en") ??
    versions[versions.length - 1]
  );
}

/**
 * Two entries are language versions of one film when they share a page. A song can have two films, its song film and its
 * lecture, each with its own page. A film without a page is told by its song.
 */
function sameFilm(a: LessonFilm, b: LessonFilm): boolean {
  return a.page || b.page ? a.page === b.page : a.song === b.song;
}

/**
 * The released lesson films for a page, one card per film: the language versions of a film (same page) count once,
 * shown in the page's language where there is one, else the first one made.
 * The ones explained in the page's language lead, the others follow newest first.
 */
export function lessonFilmsForLocale(locale: string, now: Date = new Date(), films: LessonFilm[] = LESSON_FILMS): LessonFilm[] {
  const all = releasedLessonFilms(now, films);
  const shown = all.filter((film) => film === versionForLocale(all.filter((other) => sameFilm(other, film)), locale));
  return [...shown.filter((film) => film.language === locale), ...shown.filter((film) => film.language !== locale)];
}

/** The film's other released language versions, first made first: a card names them, so each version stays one click away. */
export function otherLessonFilmVersions(film: LessonFilm, now: Date = new Date(), films: LessonFilm[] = LESSON_FILMS): LessonFilm[] {
  return releasedLessonFilms(now, films)
    .filter((other) => sameFilm(other, film) && other.slug !== film.slug)
    .reverse();
}

/**
 * The film the home page shows, out of the page's film cards (`lessonFilmsForLocale`): the newest song film a visitor of
 * this page can follow, i.e. explained in the page's language or in English. A lecture, and a film explained only in
 * another language, stay on the videos hub.
 */
export function homeLessonFilm(cards: LessonFilm[], locale: string): LessonFilm | undefined {
  return [...cards]
    .filter((film) => film.kind !== "lecture" && (film.language === locale || film.language === "en"))
    .sort((a, b) => b.publishAt.localeCompare(a.publishAt))[0];
}

/** The lesson film a song page shows: the released version explained in the page's language, else the first one made. */
export function lessonFilmForSong(
  songSlug: string,
  locale: string,
  now: Date = new Date(),
  films: LessonFilm[] = LESSON_FILMS,
): LessonFilm | undefined {
  return versionForLocale(releasedSongFilms(now, films).filter((film) => film.songSlug === songSlug), locale);
}

/** The song a film plays; a lecture plays none. */
export function songInFilm(film: LessonFilm): string | undefined {
  return film.kind === "lecture" ? undefined : film.song;
}

/** One line on a film for search engines (video data on its page, sitemap). */
export function lessonFilmDescription(film: LessonFilm): string {
  const song = songInFilm(film);
  return `${film.grammar} (${film.level})` + (song ? ` with the song ${song}` : ", explained at the board");
}

/** Every lesson film page, in list order (each page once). */
export function lessonFilmPageSlugs(films: LessonFilm[] = LESSON_FILMS): string[] {
  return [...new Set(films.map((film) => film.page).filter((page): page is string => Boolean(page)))];
}

/**
 * A lesson film's own page: the released version for the page's language (else English, else the first one made) and all
 * released versions, first made first. None before the first version is out.
 */
export function lessonFilmPage(
  page: string,
  locale: string,
  now: Date = new Date(),
  films: LessonFilm[] = LESSON_FILMS,
): { film: LessonFilm; versions: LessonFilm[] } | undefined {
  const versions = releasedLessonFilms(now, films).filter((film) => film.page === page);
  const film = versionForLocale(versions, locale);
  return film ? { film, versions: [...versions].reverse() } : undefined;
}

/** The released lesson film for a song page. */
export function releasedLessonFilmForSong(
  songSlug: string,
  now: Date = new Date(),
  films: LessonFilm[] = LESSON_FILMS,
): LessonFilm | undefined {
  return releasedSongFilms(now, films).find((film) => film.songSlug === songSlug);
}
