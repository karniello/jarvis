@echo off
rem Jarvis (fork) — instalador para Windows.
rem Autor: Ápio Carniello e Silva
rem Empresa: Marion
rem Projeto original: Jarvis, de Mateus Miranda (mateusmirandaia/jarvis) — licença MIT.
chcp 65001 >nul
title Instalador do Jarvis

echo.
echo ==========================================
echo   INSTALADOR DO JARVIS - Assistente de Voz
echo ==========================================
echo.

:: Verificar se o Python está instalado
where python >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado no sistema.
    echo       Instale o Python 3.12 em: https://python.org/downloads/
    echo       Marque "Add python.exe to PATH" durante a instalacao.
    pause
    exit /b 1
)

echo [OK] Python encontrado
python --version

:: Criar pasta de instalacao se necessario
if not exist "%APPDATA%\Jarvis" mkdir "%APPDATA%\Jarvis"

:: Instalar dependencias
echo.
echo [INFO] Instalando dependencias do Jarvis...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERRO] Falha ao instalar dependencias.
    pause
    exit /b 1
)

echo [OK] Dependencias instaladas.

:: Perguntar se deseja instalar dependencias do modo local (sem internet)
echo.
set /p INSTALL_LOCAL="Deseja instalar dependencias do modo LOCAL (sem internet)? (s/n): "
if /I "%INSTALL_LOCAL%"=="s" (
    echo [INFO] Instalando dependencias do modo local (faster-whisper, piper-tts)...
    pip install -r requirements-local.txt
    if errorlevel 1 (
        echo [AVISO] Falha ao instalar dependencias locais. Vode ainda usar o modo online.
    )
    echo [OK] Dependencias locais instaladas.
)

:: Criar atalho na Area de Trabalho
echo.
echo [INFO] Criando atalho na Area de Trabalho...
python -m jarvis --criar-atalho
if errorlevel 1 (
    echo [AVISO] Nao foi possivel criar o atalho automaticamente.
)

:: Perguntar se deseja iniciar automaticamente com o Windows
echo.
set /p STARTUP="Deseja que o Jarvis inicie automaticamente ao ligar o PC? (s/n): "
if /I "%STARTUP%"=="s" (
    echo [INFO] Adicionando Jarvis à inicializacao do Windows...
    copy "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Jarvis.lnk" "%USERPROFILE%\Desktop\Jarvis.lnk" 2>nul || (
        powershell -Command "\$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%USERPROFILE%\Desktop\Jarvis.lnk'); \$s.TargetPath='python.exe'; \$s.Arguments='-m jarvis'; \$s.WorkingDirectory='%CD%'; \$s.Save()"
    )
    echo [OK] Atalho de inicializacao criado.
)

echo.
echo ==========================================
echo   INSTALACAO CONCLUIDA!
echo ==========================================
echo.
echo Para usar o Jarvis:
echo   - Dê duplo clique no atalho "Jarvis" na Area de Trabalho
echo   - Ou abra o terminal e digite: jarvis
echo.
echo Modos de uso:
echo   jarvis          -> Modo automatico (internet ou local)
echo   jarvis --modo orb  -> Janela com voz (online)
echo   jarvis --modo local -> Modo 100% offline (sem internet)
echo   jarvis --modo texto -> Chat por texto no terminal
echo.
echo Primeira configuracao:
echo   1. Obtenha uma chave gratuita em: https://aistudio.google.com/apikey
echo   2. Abra o Jarvis e cole a chave quando solicitado
echo   3. Configure microfone, voz e permissoes
echo.
pause