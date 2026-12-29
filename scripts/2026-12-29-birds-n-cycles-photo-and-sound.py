"""Birds (punteney.com): N, or one ↻ button, cycles the photo and the call together.

Replaces the front of Image + Sound → Name (see 2026-12-29-birds-image-and-sound-front.py), which
had separate buttons and keys for each. The back is unchanged. Changing a template makes Anki's
next sync a one-way full sync.
"""

NOTETYPE = "Birds (punteney.com)"
TEMPLATE = "Image + Sound → Name"

FRONT = """\
{{#Images}}
<div id="front-img" class="container image"></div>
<div id="img-data" style="display: none">{{Images}}</div>
{{/Images}}

{{#Sounds}}
<div id="front-aud" class="container"></div>
<div id="sound-data" style="display: none">{{Sounds}}</div>
{{/Sounds}}

<div class="container">
	<button class="reroll" id="btn" onclick="next_both()"><b> ↻ (N) </b></button>
</div>

<script type="text/javascript">
var imgData = document.querySelector('#img-data');
var images = imgData ? imgData.children : [];
var imgIdx = Math.floor(Math.random() * images.length);

var soundData = document.querySelector('#sound-data');
var sounds = soundData ? soundData.children : [];
var soundIdx = Math.floor(Math.random() * sounds.length);

if (images.length <= 1 && sounds.length <= 1) {
	document.querySelector('#btn').style.display = "none";
}

function show_img() {
	if (!images.length) { return; }
	document.querySelector('#front-img').innerHTML = images[imgIdx].outerHTML;
}

function play_sound() {
	if (!sounds.length) { return; }
	var el = sounds[soundIdx].cloneNode(true);
	var sonogram = el.querySelector('img');
	if (sonogram) { sonogram.remove(); }
	var front = document.querySelector('#front-aud');
	front.innerHTML = '';
	front.appendChild(el);
	var audio = front.querySelector('audio');
	if (audio) { audio.play().catch(function () {}); }
}

function next_both() {
	if (images.length) { imgIdx = (imgIdx + 1) % images.length; }
	if (sounds.length) { soundIdx = (soundIdx + 1) % sounds.length; }
	show_img();
	play_sound();
}

show_img();
play_sound();

if (!window.imageSoundBothListenerAdded) {
	document.addEventListener('keyup', function (event) {
		var key = event.key;
		if ((key === 'n' || key === 'N') && document.querySelector('#btn')) { next_both(); }
	});
	window.imageSoundBothListenerAdded = true;
}
</script>
"""


def run(col):
    nt = col.models.by_name(NOTETYPE)
    (tmpl,) = [t for t in nt["tmpls"] if t["name"] == TEMPLATE]
    tmpl["qfmt"] = FRONT
    col.models.update_dict(nt)
    return f"{NOTETYPE}: replaced the front of {TEMPLATE!r}"
