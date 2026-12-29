using UnrealBuildTool;

public class HeyBibleWorldTarget : TargetRules
{
	public HeyBibleWorldTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("HeyBibleWorld");
	}
}
