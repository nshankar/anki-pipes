"""Birds (punteney.com): the Image → Name card shows a random photo and a random call.

Edits the template in place, so the cards keep their schedule and review history. The back is
unchanged. Changing a template makes Anki's next sync a one-way full sync.
"""

NOTETYPE = "Birds (punteney.com)"
OLD_NAME = "Image → Name"
NEW_NAME = "Image + Sound → Name"

FRONT = """\
{{#Images}}
<div id="front-img" class="container image"></div>
<div class="container">
	<button class="reroll" id="img-btn" onclick="next_img()"><b> ↻ photo (N) </b></button>
</div>
<div id="img-data" style="display: none">{{Images}}</div>
{{/Images}}

{{#Sounds}}
<div id="front-aud" class="container"></div>
<div class="container">
	<button class="reroll" id="aud-btn" onclick="next_sound()"><b> ↻ sound (M) </b></button>
</div>
<div id="sound-data" style="display: none">{{Sounds}}</div>
{{/Sounds}}

<script type="text/javascript">
var imgData = document.querySelector('#img-data');
var images = imgData ? imgData.children : [];
var imgIdx = Math.floor(Math.random() * images.length);

var soundData = document.querySelector('#sound-data');
var sounds = soundData ? soundData.children : [];
var soundIdx = Math.floor(Math.random() * sounds.length);

if (images.length <= 1 && document.querySelector('#img-btn')) {
	document.querySelector('#img-btn').style.display = "none";
}
if (sounds.length <= 1 && document.querySelector('#aud-btn')) {
	document.querySelector('#aud-btn').style.display = "none";
}

function show_img() {
	if (!images.length) { return; }
	document.querySelector('#front-img').innerHTML = images[imgIdx].outerHTML;
}

function next_img() {
	imgIdx = (imgIdx + 1) % images.length;
	show_img();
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

function next_sound() {
	soundIdx = (soundIdx + 1) % sounds.length;
	play_sound();
}

show_img();
play_sound();

if (!window.imageSoundListenerAdded) {
	document.addEventListener('keyup', function (event) {
		var key = event.key;
		if ((key === 'n' || key === 'N') && document.querySelector('#front-img')) { next_img(); }
		if ((key === 'm' || key === 'M') && document.querySelector('#front-aud')) { next_sound(); }
	});
	window.imageSoundListenerAdded = true;
}
</script>
"""


def run(col):
    nt = col.models.by_name(NOTETYPE)
    (tmpl,) = [t for t in nt["tmpls"] if t["name"] == OLD_NAME]
    tmpl["name"] = NEW_NAME
    tmpl["qfmt"] = FRONT
    col.models.update_dict(nt)
    return f"{NOTETYPE}: renamed {OLD_NAME!r} to {NEW_NAME!r} and replaced its front"
