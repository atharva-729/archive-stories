/* Export a built story for the reel renderer (reel/story_to_reel.py).
 *
 * Reads the slide canvases the player has already drawn (one .slide per story slide, in order), so it needs no
 * access to the page's internals beyond the story object itself.
 *
 *   ArchiveReel.collect(story)  -> {manifest, files: {name: dataURL}}
 *   ArchiveReel.download(story) -> downloads story.json and slide_NN.png (+ slide_NN_raw.png for a before/after)
 *
 * Manifest (story.json):
 *   {title, size:[w,h], slides:[{layout, word, caption, photos, edit, images:[...], motion:'kb'|'wipe'|null}]}
 * For a before/after slide, images is [raw, edited] and the renderer does the wipe itself.
 */
(function () {
  function collect(story, root) {
    const els = [...(root || document).querySelectorAll('#slides .slide')];
    if (!story || !story.slides || els.length !== story.slides.length)
      throw new Error(`story has ${story && story.slides ? story.slides.length : 0} slides, page shows ${els.length}`);
    const files = {}, slides = [];
    let size = null;
    els.forEach((el, i) => {
      const s = story.slides[i], cvs = [...el.querySelectorAll('canvas')], nn = String(i + 1).padStart(2, '0');
      const wipe = cvs.some(c => c.classList.contains('aft')), kb = cvs.some(c => c.classList.contains('kb'));
      const names = cvs.length > 1 ? [`slide_${nn}_raw.png`, `slide_${nn}.png`] : [`slide_${nn}.png`];
      cvs.slice(0, names.length).forEach((c, k) => { files[names[k]] = c.toDataURL('image/png'); size = size || [c.width, c.height] });
      slides.push({layout: s.layout, word: s.word || '', caption: s.caption || '', photos: s.photos || [], edit: s.edit || '',
                   images: names, motion: wipe ? 'wipe' : kb ? 'kb' : null});
    });
    return {manifest: {title: story.title || 'Archive story', size, slides}, files};
  }

  async function download(story) {
    const {manifest, files} = collect(story);
    const save = (href, name) => { const a = document.createElement('a'); a.href = href; a.download = name; document.body.append(a); a.click(); a.remove() };
    const url = URL.createObjectURL(new Blob([JSON.stringify(manifest, null, 1)], {type: 'application/json'}));
    save(url, 'story.json'); setTimeout(() => URL.revokeObjectURL(url), 5000);
    for (const [name, href] of Object.entries(files)) { await new Promise(r => setTimeout(r, 250)); save(href, name) }   // browsers drop bursts of downloads
    return manifest;
  }

  window.ArchiveReel = {collect, download};
})();
