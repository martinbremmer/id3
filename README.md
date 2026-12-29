# ID3

MP3 ID3 updater for Mazda


## Reason

My Mazda 3 has the media system Connect with Gracenote.  
Gracenote normally overrules the album art embedded in MP3 files.  

I've taken control of Gracenote overruling album art embedded in my MP3 files.  
But Mazda Connect can't display a few of those album images.

I also was interested in how ID3 worked.

Combining that (small) problem with my interest, I decided to create a script that'll automatically update the album art in an MP3 to something that Mazda Connect can handle.  
It was easier to also update the ID3 version to v2.4.0 to be consistent.


## References

- https://id3.org/id3v2.4.0-structure
- https://mutagen-specs.readthedocs.io/en/latest/id3/id3v2.4.0-frames.html
- https://forum.miata.net/vb/showthread.php?t=781085
- https://21stcenturyfiat124spider.wordpress.com/2022/12/05/gracenote-music-database-version-12-update/
  * I've updated Gracenote using the disabling instructions. However, now Mazda Connect sometimes randomly 'does' stuff when the car is (almost) at a standstill. I don't know if that is related...
