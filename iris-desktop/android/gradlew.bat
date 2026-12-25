@rem
@rem Copyright 2023 the original author or authors.
@rem
@rem Licensed under the Apache License, Version 2.0 (the "License");
@rem you may not use this file except in compliance with the License.
@rem You may obtain a copy of the License at
@rem
@rem      https://www.apache.org/licenses/LICENSE-2.0
@rem
@rem Unless required by applicable law or agreed to in writing, software
@rem distributed under the License is distributed on an "AS IS" BASIS,
@rem WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
@rem See the License for the specific language governing permissions and
@rem limitations under the License.
@rem

@if "%DEBUG%"=="" @set @DEBUG=OFF
@rem %GRADLE_OPTS% and %JAVA_OPTS% are not passed to the Gradle daemon.
@setlocal

@rem Find java.exe
if defined JAVA_HOME goto findJavaFromJavaHome

set JAVA_EXE=java.exe
%JAVA_EXE% -version >NUL 2>&1
if "%ERRORLEVEL%"=="0" goto init

echo.
echo ERROR: JAVA_HOME is not set and no 'java' command could be found in your PATH.
echo.
echo Please install the JDK 17 or newer.
echo   https://adoptium.net/
goto fail

:findJavaFromJavaHome
set JAVA_EXE=%JAVA_HOME%\bin\java.exe
if exist "%JAVA_EXE%" goto init

echo.
echo ERROR: JAVA_HOME is set to an invalid directory: %JAVA_HOME%
echo.
echo Please set the JAVA_HOME variable in your environment to match the
echo location of your Java installation.
goto fail

:init
@rem Get command-line arguments, handling Windows variants

if not "%OS%"=="" goto Windows95

:Win9x
@rem Windows 95/98/Me does not support quoting arguments containing spaces.
@rem getArguments therefore treats arguments as a single sequence.
set ARGV=
:setArg
if "%~1"=="" goto doneSetArg
set ARGV=%ARGV% %1
shift /1
goto :setArg

:setArg

@rem Add trailing quotes when arguments contain whitespace.
if "%~1"=="" goto doneArg
set ARGV=%ARGV%"%1"
shift /1
goto :setArg

:doneArg

@rem JVM_OPTS are environment variables set by the end-user to configure
@rem the JVM to be used to run Gradle.
@rem GRADLE_OPTS are environment variables set by the user to
@rem configure the Gradle daemon.
if not "%GRADLE_OPTS%"=="" goto gradleOptsSet

if not "%JAVA_OPTS%"=="" goto javaOptsSet

set JAVA_OPTS=-Xmx256m "-Xms64m"

:javaOptsSet
if not "%GRADLE_OPTS%"=="" goto gradleOptsSet

:gradleOptsSet
@rem Collect all arguments for the java command:
@rem   * JAVA_OPTS
@rem   * GRADLE_OPTS
@rem   * command line args

set CLASSPATH=%APP_HOME%\gradle\wrapper\gradle-wrapper.jar

@rem Execute Gradle
"%JAVA_EXE%" %JAVA_OPTS% %GRADLE_OPTS% -classpath "%CLASSPATH%" org.gradle.wrapper.GradleWrapperMain %*

:end
@rem End of script

@rem The end local block to undo any @local command.
@endlocal
goto :eof

:fail
@rem Set variable GRADLE_EXIT_CONSOLE if you need the _JAVA_OPTIONS environment variable.
set EXIT_CODE=1
if not "%GRADLE_EXIT_CONSOLE%"=="" exit %EXIT_CODE%
exit /b %EXIT_CODE%

:Windows95
@rem Windows 95/98/Me does not support command lines longer than 8192 characters.
@rem In order to work around this limitation, we split the arguments into
@rem chunks of 8180 characters and invoke gradlew.bat recursively for each chunk.
goto :cmdLineArgs
