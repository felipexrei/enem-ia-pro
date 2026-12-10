Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = baseDir

On Error Resume Next
rc = shell.Run("pythonw -c ""import kivy""", 0, True)
If Err.Number = 0 And rc = 0 Then
    shell.Run "pythonw """ & baseDir & "\enem_app_native.py""", 0, False
Else
    On Error GoTo 0
    If fso.FileExists(baseDir & "\ENEM_IA_PRO.exe") Then
        shell.Run """" & baseDir & "\ENEM_IA_PRO.exe""", 1, False
    ElseIf fso.FileExists(baseDir & "\ENEM_IA_PRO\ENEM_IA_PRO.exe") Then
        shell.Run """" & baseDir & "\ENEM_IA_PRO\ENEM_IA_PRO.exe""", 1, False
    Else
        shell.Run """" & baseDir & "\Abrir ENEM IA PRO (Sem Bloqueio).bat""", 1, False
    End If
End If
