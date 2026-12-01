# Güvenlik / Security

Yalıtımı aşan bir durum (bir hakemin dosya yazabilmesi, çağrı klasörü dışını okuyabilmesi, ağa çıkabilmesi, istemlerin
başka bir modele sızması) ya da kimlik bilgisi/kişisel veri sızıntısı bulduysanız lütfen **herkese açık issue açmayın**.
GitHub'daki "Security → Report a vulnerability" (özel güvenlik bildirimi) yolunu kullanın.

If you find an isolation bypass (a reviewer writing files, reading outside its call folder, reaching the network, prompts
leaking to another model) or a credential/personal-data leak, please **do not open a public issue**. Use GitHub's
"Security → Report a vulnerability" (private advisory).

Bildirimde şunları yazın / Please include: CLI adı ve sürümü, `theaipanel doctor --json` (yollar gözden geçirilmiş),
yeniden üretme adımları, mümkünse `theaipanel dogrula` çıktısı. Metninizi paylaşmayın; bunun yerine yapay bir örnek kullanın.
CLI name and version, `theaipanel doctor --json` (with the paths reviewed), steps to reproduce, and the `theaipanel verify`
output if possible. Do not share your text; use a made-up sample instead.
