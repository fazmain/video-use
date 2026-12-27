O=${LURE_CACHE:-cache}
ffmpeg -y -nostdin -v error -i $O/film1080.mp4 -i $O/sound.wav -map 0:v -map 1:a -c:v copy -bsf:v filter_units=remove_types=6 -c:a aac -b:a 320k -ar 48000 -t 148 -map_metadata -1 -map_chapters -1 -fflags +bitexact -flags:v +bitexact -flags:a +bitexact -movflags +faststart /root/trial/fall/out/film.mp4
