<# check-elogistic.ps1 - is everything of BoilerMech Logistics working? Run on the VM as administrator.
   Changes nothing. -MailTo <address> also sends one test e-mail. #>
param([string]$MailTo = '')
$python = 'C:\apps\elogistic\backend\python\python.exe'
$more = @(); if ($MailTo) { $more = @('--mail-to', $MailTo) }
& $python -X utf8 'C:\apps\elogistic\backend\move\check_vm.py' @more
