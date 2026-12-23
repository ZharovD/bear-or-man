// Copyright Epic Games, Inc. All Rights Reserved.

using UnrealBuildTool;
using System.Collections.Generic;

public class Bear_or_manEditorTarget : TargetRules
{
	public Bear_or_manEditorTarget( TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		ExtraModuleNames.AddRange( new string[] { "Bear_or_man" } );
	}
}
