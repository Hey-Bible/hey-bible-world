using UnrealBuildTool;

public class HeyBibleWorldEditorTarget : TargetRules
{
	public HeyBibleWorldEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("HeyBibleWorld");
	}
}
